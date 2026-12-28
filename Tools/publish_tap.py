"""Publish a stable no-store version to the Homebrew tap from a clean checkout."""
import argparse
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from prepare_tap import prepare, source

TAP = "git@github.com:adlerjohn/homebrew-tap.git"
CASK = "Casks/no-store.rb"


def version_from_tag(tag):
    if not re.fullmatch(r"v?(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*)){2}", tag):
        raise ValueError(f"Expected a stable tag such as v1.2.3, got {tag!r}")
    return tag.lstrip("v")


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def publish(tag, *, dry_run, remote=TAP, revision="HEAD"):
    version = version_from_tag(tag)
    commit = git(source, "rev-parse", "--verify", "--end-of-options", revision + "^{commit}")
    for attempt in range(3):
        # Start from the latest main each time, including other utilities' changes.
        with TemporaryDirectory() as tmp:
            tap = Path(tmp) / "tap"
            git(tmp, "clone", "-q", "--branch", "main", "--single-branch", remote, str(tap))
            base = git(tap, "rev-parse", "HEAD")
            cask = (tap / CASK).read_text()
            current = re.search(r'^  version "([0-9]+\.[0-9]+\.[0-9]+)"$', cask, re.M)
            if current is None:
                raise ValueError("Cannot determine the published no-store version")
            previous = current[1]
            if tuple(map(int, version.split("."))) < tuple(map(int, previous.split("."))):
                print(f"Skipping {version}. The tap already has {previous}.")
                return
            archive = f"Source/no-store-{version}.tar.gz"
            if version == previous:
                if (f"# adlerjohn/no-store source revision {commit}\n" not in cask
                        or not (tap / archive).is_file()):
                    raise ValueError(f"{version} already exists with different or incomplete source")
                print(f"Already published {version} at {commit}.")
                return
            prepare(tap, version, commit)
            git(tap, "add", "--", CASK, archive)
            git(tap, "diff", "--cached", "--check")
            subprocess.run(["ruby", "-c", str(tap / CASK)], check=True)
            git(tap, "-c", "user.name=github-actions[bot]", "-c",
                "user.email=41898282+github-actions[bot]@users.noreply.github.com",
                "commit", "-qm", f"Update no-store to {version}")
            try:
                git(tap, "push", *(["--dry-run"] if dry_run else []), "origin", "HEAD:refs/heads/main")
            except subprocess.CalledProcessError:
                # Retry a non-fast-forward race without ever force pushing.
                if attempt == 2 or git(tap, "ls-remote", "origin", "refs/heads/main").split()[0] == base:
                    raise
                continue
            print(f"{'Previewed' if dry_run else 'Published'} no-store {version} from {commit}.")
            return


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tag")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    publish(args.tag, dry_run=args.dry_run)
