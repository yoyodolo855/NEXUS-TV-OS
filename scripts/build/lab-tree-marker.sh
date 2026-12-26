#!/usr/bin/env bash
# Host only. Tag one of the lab DTB copies so a boot can say which of the two
# embedded trees the loader passed. The two copies differ only in this one
# string; nothing here changes what either tree means to the kernel.
#
# Usage:
#   lab-tree-marker.sh apply  INPUT.dtb OUTPUT.dtb TAG
#   lab-tree-marker.sh check  TREE.dtb TAG
#
# The tag lands in /reserved-memory/nexus-ramboot-marker/nexus,present. The node
# has no reg and no size, so drivers/of/fdt.c skips it in fdt_scan_reserved_mem()
# (no reg -> no memblock reservation) and in fdt_init_reserved_mem() (no size ->
# never stored), and no device references it. status "disabled" makes that
# explicit. Being a plain FDT string under a node the kernel keeps, the tag
# reaches /proc/device-tree/reserved-memory/nexus-ramboot-marker/nexus,present.
set -euo pipefail
node=/reserved-memory/nexus-ramboot-marker
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
fail() { echo "Lab tree marker: $*" >&2; exit 1; }

# The tag is a property value printed on a console line and in pstore, so keep
# it to lowercase letters, digits and hyphens: greppable, and free of characters
# that would need escaping. Values are not procfs node names, so '.' would be
# legal there, but restricting it keeps the tag a single tidy word.
tag_ok() { [[ $1 =~ ^[a-z0-9][a-z0-9-]{0,15}$ ]]; }

case ${1:-}:$# in
  apply:4)
    src=$2; dst=$3; tag=$4
    tag_ok "$tag" || fail "tag '$tag' is not 1-16 lowercase letters, digits or hyphens"
    [[ -f $src ]] || fail "no such DTB: $src"
    [[ ! -e $dst && ! -L $dst ]] || fail "output exists: $dst"
    set -C
    cat -- "$src" > "$dst"
    # Remove a half-written output on any failure; a clean run keeps it.
    succeed=
    trap 'if [ -z "$succeed" ]; then rm -f -- "$dst"; fi; rm -rf -- "$work"' EXIT
    fdtput -c "$dst" "$node"
    fdtput -t s "$dst" "$node" status disabled
    fdtput -t s "$dst" "$node" nexus,present "$tag"
    [[ $(fdtget -t s "$dst" "$node" nexus,present) == "$tag" ]] || fail 'tag did not read back'
    [[ $(fdtget -t s "$dst" "$node" status) == disabled ]] || fail 'status did not read back'
    # The decoded trees must be identical once the marker node is removed from
    # both, so this step can only ever add that node and nothing else.
    dtc -q -I dtb -O dts -o "$work/before.dts" "$src"
    dtc -q -I dtb -O dts -o "$work/after.dts" "$dst"
    for f in before after; do
      awk -v name="${node##*/}" '
        { lines[NR] = $0 }
        END {
          for (i = 1; i <= NR; i++) {
            if (skip) {
              if (lines[i] ~ /^[[:space:]]*\};/) {
                skip = 0
                # Drop the blank line dtc prints after a node, if there is one.
                if (i + 1 <= NR && lines[i + 1] ~ /^[[:space:]]*$/) i++
              }
              continue
            }
            if (lines[i] ~ ("^[[:space:]]*" name "[[:space:]]*\\{")) { skip = 1; removed++; continue }
            print lines[i]
          }
          if (removed > 1) exit 1
        }' "$work/$f.dts" > "$work/$f.stripped"
    done
    cmp -s "$work/before.stripped" "$work/after.stripped" ||
      fail 'this step changed more than the marker node'
    succeed=1
    echo "Lab tree marker: $dst tag=$tag"
    ;;
  check:3)
    tree=$2; tag=$3
    tag_ok "$tag" || fail "tag '$tag' is not 1-16 lowercase letters, digits or hyphens"
    [[ -f $tree ]] || fail "no such DTB: $tree"
    got=$(fdtget -t s "$tree" "$node" nexus,present 2>/dev/null) ||
      fail "$tree has no $node/nexus,present"
    [[ $got == "$tag" ]] || fail "$tree tag is '$got', expected '$tag'"
    [[ $(fdtget -t s "$tree" "$node" status) == disabled ]] || fail "$node status must be disabled"
    # A reg or size property would make the kernel act on the node; refuse either.
    props=$(fdtget -p "$tree" "$node") || fail "cannot list $node properties"
    if grep -qx -e reg -e size <<< "$props"; then
      fail "$node must have no reg or size property"
    fi
    echo "Lab tree marker: $tree tag=$tag verified inert"
    ;;
  *) fail 'expected apply INPUT.dtb OUTPUT.dtb TAG or check TREE.dtb TAG' ;;
esac
