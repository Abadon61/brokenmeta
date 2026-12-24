"""Fast deploy sync: copy only the files of site_build/dist that really changed into the deploy worktree.

Why: `robocopy /MIR` rewrites all ~28,000 files because every build gives them a new mtime, so git then re-reads and
re-hashes all of them (10-20 minutes on Windows). This script compares size + content hash instead, copies only the
files that differ, deletes the ones that disappeared, and leaves every unchanged file untouched (same mtime), so
`git add` / `git status` stay fast.

Usage (from site_build/):
    py deploy_sync.py [--deploy "D:/Site internet/brokenmeta-deploy"] [--dry-run]
Then, in the deploy folder, commit and push:
    git add -A && git commit -m "Deploy <sha>: ..." && git push origin deploy

Never touches `.git` (a file there: the deploy folder is a linked worktree).
"""
import argparse
import hashlib
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DEPLOY = Path("D:/Site internet/brokenmeta-deploy")


def digest(p: Path) -> str:
    h = hashlib.sha1()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def walk(root: Path):
    out = {}
    for dp, dn, fn in os.walk(root):
        if ".git" in dn:
            dn.remove(".git")  # a directory named .git (never expected here)
        for n in fn:
            if n == ".git" and Path(dp) == root:
                continue  # the worktree's .git file
            p = Path(dp) / n
            out[p.relative_to(root).as_posix()] = p
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default=str(HERE / "dist"))
    ap.add_argument("--deploy", default=str(DEFAULT_DEPLOY))
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    dist, dep = Path(a.dist), Path(a.deploy)
    if not dist.is_dir() or not dep.is_dir():
        sys.exit("dist or deploy folder missing")
    if not (dep / ".git").exists():
        sys.exit("deploy folder has no .git: refusing to sync")

    src, dst = walk(dist), walk(dep)
    added = changed = same = 0
    for rel, sp in src.items():
        dp = dst.get(rel)
        if dp is None:
            added += 1
        else:
            if sp.stat().st_size == dp.stat().st_size and digest(sp) == digest(dp):
                same += 1
                continue
            changed += 1
        if not a.dry_run:
            target = dep / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(sp, target)
    removed = [rel for rel in dst if rel not in src]
    if not a.dry_run:
        for rel in removed:
            (dep / rel).unlink()
    print(f"unchanged {same}, added {added}, changed {changed}, removed {len(removed)}" + (" (dry run)" if a.dry_run else ""))
    for rel in removed[:15]:
        print("  removed:", rel)
    if len(removed) > 15:
        print(f"  ... and {len(removed) - 15} more")


if __name__ == "__main__":
    main()
