#!/usr/bin/env python3
"""Check that every relative link and in-page anchor in tracked Markdown resolves.

Usage: python3 -I -B scripts/docs/check_markdown_links.py [ROOT]

Checks, for every `*.md` file under ROOT (excluding common vendor/build output
directories):
  * `[text](target)` and `![alt](target)` with a relative or root-relative path
    resolve to an existing file (or directory containing README.md);
  * `#fragment` links and `path#fragment` links resolve to a heading anchor in
    the destination file (GitHub-style slugs);
  * reference-style link definitions `[id]: target`.

External links (`http:`, `https:`, `mailto:`) are not fetched. Exit status is
0 when nothing is broken, 1 otherwise. No network and no device access.
"""

import os
import re
import sys

SKIP_DIRS = {
    ".git",
    "node_modules",
    "out",
    "graphify-out",
    "target",
    "build",
    ".gradle",
    ".idea",
}

LINK_RE = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+[\"'][^)]*[\"'])?\s*\)")
REF_RE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)", re.MULTILINE)
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.*?)\s*#*\s*$", re.MULTILINE)
FENCE_RE = re.compile(r"^(```|~~~).*?^\1", re.MULTILINE | re.DOTALL)


def strip_code(text):
    return FENCE_RE.sub("", text)


def slug(heading):
    text = heading.strip().lower()
    text = re.sub(r"`", "", text)
    text = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"[^\w\- ]", "", text, flags=re.UNICODE)
    text = text.replace(" ", "-")
    return text


def anchors(path, cache):
    if path in cache:
        return cache[path]
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            body = strip_code(fh.read())
    except OSError:
        cache[path] = set()
        return cache[path]
    seen = {}
    out = set()
    for match in HEADING_RE.finditer(body):
        base = slug(match.group(2))
        count = seen.get(base, 0)
        seen[base] = count + 1
        out.add(base if count == 0 else "%s-%d" % (base, count))
    cache[path] = out
    return out


def markdown_files(root):
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".git")
        )
        for name in sorted(filenames):
            if name.endswith(".md"):
                yield os.path.join(dirpath, name)


def resolve_targets(path, text):
    targets = []
    for match in LINK_RE.finditer(text):
        targets.append(match.group(1))
    for match in REF_RE.finditer(text):
        targets.append(match.group(1))
    return targets


def main(argv):
    if len(argv) > 1:
        root = os.path.abspath(argv[1])
    else:
        root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    cache = {}
    broken = []
    total = 0
    files = 0
    for doc in markdown_files(root):
        files += 1
        with open(doc, "r", encoding="utf-8", errors="replace") as fh:
            text = strip_code(fh.read())
        rel_doc = os.path.relpath(doc, root)
        for target in resolve_targets(doc, text):
            if re.match(r"^(https?:|mailto:|ftp:|tel:)", target):
                continue
            total += 1
            path_part, _, fragment = target.partition("#")
            if path_part == "":
                dest = doc
            else:
                dest = path_part
                if dest.startswith("/"):
                    dest = dest.lstrip("/")
                    dest = os.path.join(root, dest)
                else:
                    dest = os.path.normpath(os.path.join(os.path.dirname(doc), dest))
            if os.path.isdir(dest):
                if fragment:
                    # A directory target with a fragment resolves through its
                    # README.md, and the fragment must then match that file.
                    # Without a README there is nothing to match against.
                    readme = os.path.join(dest, "README.md")
                    if not os.path.isfile(readme):
                        # Report both facts: the target is a directory, so a
                        # fragment cannot bind to it, and it has no README.md to
                        # serve as its page.
                        broken.append((rel_doc, target,
                                       "anchor on non-file; directory has no README.md"))
                        continue
                    if fragment not in anchors(readme, cache):
                        broken.append((rel_doc, target, "missing anchor"))
                    continue
                dest = os.path.join(dest, "README.md")
                if not os.path.isfile(dest):
                    broken.append((rel_doc, target, "directory has no README.md"))
                    continue
            if not os.path.exists(dest):
                broken.append((rel_doc, target, "missing file"))
                continue
            if fragment:
                if not os.path.isfile(dest):
                    broken.append((rel_doc, target, "anchor on non-file"))
                    continue
                if fragment not in anchors(dest, cache):
                    broken.append((rel_doc, target, "missing anchor"))
    print("checked %d markdown files, %d local links" % (files, total))
    if broken:
        for rel_doc, target, why in broken:
            print("BROKEN %s -> %s (%s)" % (rel_doc, target, why))
        print("%d broken link(s)" % len(broken))
        return 1
    print("all local links resolve")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
