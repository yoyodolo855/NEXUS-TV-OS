#!/usr/bin/env bash
# Host-only dry merge of the 4.19 diagnostic-boot fragment.
#
# Two modes, neither of which compiles anything:
#
#   configure  Merge the fragment over a resolved stock 4.19 .config with the
#              target kernel's own merge_config.sh, then olddefconfig. This
#              still needs the 4.19 source tree and its host kconfig tools.
#   verify     Validate an already merged .config without touching the kernel.
#
# Both run check-diagnostic-boot-config.py and end with a symbol report.
set -euo pipefail
root=$(cd "$(dirname "$0")/../.." && pwd)
fragment=$root/kernel/configs/diagnostic-boot-4.19.config
checker=$root/scripts/build/check-diagnostic-boot-config.py

usage() {
  cat >&2 <<'USAGE'
usage: diagnostic-boot-config.sh verify CONFIG [--cmdline LINE]
       diagnostic-boot-config.sh configure KERNEL_SRC STOCK_CONFIG [--cmdline LINE]
USAGE
  exit 2
}

# The ramoops dump_oops parameter lives in the DT, but a diagnostic init may
# pass its own bootargs. Require it on the cmdline only when one is supplied.
cmdline=
positional=()
while (( $# )); do
  case $1 in
    --cmdline) [[ $# -ge 2 ]] || usage; cmdline=$2; shift 2 ;;
    --cmdline=*) cmdline=${1#*=}; shift ;;
    --) shift; positional+=("$@"); break ;;
    -h|--help) usage ;;
    -*) echo "Unknown option: $1" >&2; usage ;;
    *) positional+=("$1"); shift ;;
  esac
done
[[ -s $fragment ]] || { echo 'Missing or empty diagnostic-boot fragment' >&2; exit 1; }

case ${positional[0]:-} in
  verify)
    (( ${#positional[@]} == 2 )) || usage
    config=$(realpath "${positional[1]}")
    ;;
  configure)
    (( ${#positional[@]} == 3 )) || usage
    kernel=$(realpath "${positional[1]}")
    stock=$(realpath "${positional[2]}")
    [[ -d $kernel ]] || { echo "Not a directory: $kernel" >&2; exit 1; }
    [[ -x $kernel/scripts/kconfig/merge_config.sh ]] ||
      { echo "No scripts/kconfig/merge_config.sh in $kernel" >&2; exit 1; }
    [[ -s $stock ]] || { echo "Missing stock config: $stock" >&2; exit 1; }
    # Never write the kernel source tree: work in a temporary output dir.
    work=$(mktemp -d "${TMPDIR:-/tmp}/diag-boot-config.XXXXXXXX")
    trap 'rm -rf -- "$work"' EXIT
    cp -- "$stock" "$work/.config"
    export ARCH=arm64
    unset KCONFIG_CONFIG MAKEFLAGS KBUILD_OUTPUT
    echo "Dry merge into $work (.config only, no compile)"
    # merge_config.sh -m exits 1 on a conflicting fragment line. Keep going so
    # the checker reports which symbol disagrees instead of a bare exit.
    (cd "$work" && sh "$kernel/scripts/kconfig/merge_config.sh" -m .config "$fragment") || merged=1
    make -C "$kernel" O="$work" olddefconfig
    config=$work/.config
    [[ ${merged:-0} == 0 ]] || echo 'merge_config.sh reported a conflict' >&2
    ;;
  *) usage ;;
esac

[[ -s $config ]] || { echo "Missing config: $config" >&2; exit 1; }
python3 -I -B "$checker" "$config" "$fragment"
if [[ -n $cmdline ]]; then
  python3 -I -B "$checker" --cmdline "$cmdline"
fi

echo '--- diagnostic-boot settings in the resolved config ---'
for symbol in KEXEC NETCONSOLE PSTORE PSTORE_RAM PSTORE_CONSOLE PSTORE_PMSG; do
  value=$(grep -E "^CONFIG_$symbol=|^# CONFIG_$symbol is not set$" "$config" || true)
  printf '%s\n' "${value:-CONFIG_$symbol=absent}"
done
echo DIAGNOSTIC_BOOT_CONFIG_OK
