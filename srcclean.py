#!/usr/bin/env python3
"""Remove outdated source downloads from AUR build directories.

paccache only handles built packages; the downloads of earlier versions stay
behind. usage: srcclean.py [--dry-run] DIR...
"""
import os
import subprocess
import sys

# Only typical downloads; patches or notes someone put there are left alone
SUFFIXES = (".gz", ".xz", ".bz2", ".zst", ".lz", ".lz4", ".lzma", ".tgz", ".txz", ".tbz2", ".tar",
            ".zip", ".7z", ".rar", ".deb", ".rpm", ".appimage", ".snap", ".jar", ".whl", ".crate",
            ".sig", ".asc", ".sign")


def current_sources(srcinfo):
    """File names of (all sources, remote sources) listed in a .SRCINFO."""
    names, remote = set(), set()
    with open(srcinfo, encoding="utf-8", errors="replace") as f:
        for line in f:
            key, sep, value = line.strip().partition(" = ")
            if not sep or not (key == "source" or key.startswith("source_")):
                continue
            name, renamed, url = value.partition("::")
            if not renamed:
                url, name = value, value.rsplit("/", 1)[-1]
            found = {name, name.split("#", 1)[0]}
            names |= found
            if "://" in url:
                remote |= found
    return names, remote


def outdated(directory):
    """Untracked downloads in a build directory that the current version does not use."""
    srcinfo = os.path.join(directory, ".SRCINFO")
    if not os.path.isfile(srcinfo) or not os.path.exists(os.path.join(directory, ".git")):
        return []
    names, remote = current_sources(srcinfo)
    # Current version not downloaded (yet) or .SRCINFO out of date: keep everything
    if not any(os.path.isfile(os.path.join(directory, n)) for n in remote):
        return []
    git = subprocess.run(["git", "-C", directory, "ls-files", "-z"], capture_output=True)
    if git.returncode != 0:
        return []
    keep = names | set(os.fsdecode(git.stdout).split("\0"))
    return sorted(e.path for e in os.scandir(directory)
                  if e.is_file(follow_symlinks=False) and e.name not in keep
                  and e.name.lower().endswith(SUFFIXES)
                  and ".pkg.tar" not in e.name and ".src.tar" not in e.name)


def main(args):
    dry = "--dry-run" in args
    count = size = 0
    for directory in (a for a in args if a != "--dry-run"):
        try:
            for path in outdated(directory):
                bytes_ = os.path.getsize(path)
                if not dry:
                    os.remove(path)
                print(("would remove " if dry else "removed ") + os.path.basename(path))
                count += 1
                size += bytes_
        except OSError as e:
            print(f"skipped {directory}: {e}")
    if count:
        verb = "would be removed" if dry else "removed"
        print(f"==> {count} old source files {verb} (disk space saved: {size / 2**20:.2f} MiB)")
    else:
        print("==> no old source files found")


if __name__ == "__main__":
    main(sys.argv[1:])
