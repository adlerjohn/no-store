"""Run real Git pushes against a disposable tap, never the production remote."""
import hashlib
from pathlib import Path
import subprocess
import sys
import tarfile
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "Tools"))
from publish_tap import CASK, git, publish, source, version_from_tag


def rejected(operation):
    try:
        operation()
    except ValueError:
        return
    raise AssertionError("Invalid release accepted")


for tag in ["v1.0.0-alpha", "release-1.0.0", "v1.2", "01.2.3", "v2.0.0+build", "v1.2.3/other"]:
    rejected(lambda: version_from_tag(tag))
assert version_from_tag("v1.0.0") == version_from_tag("1.0.0") == "1.0.0"

with TemporaryDirectory() as tmp:
    bare = Path(tmp) / "tap.git"
    repo = Path(tmp) / "seed"
    git(tmp, "init", "-q", "--bare", "-b", "main", str(bare))
    git(tmp, "init", "-q", "-b", "main", str(repo))
    (repo / "Casks").mkdir()
    (repo / CASK).write_text('cask "no-store" do\n  version "0.9.0"\nend\n')
    (repo / "Casks/other.rb").write_text("# unrelated tool\n")
    git(repo, "add", ".")
    git(repo, "-c", "user.name=test", "-c", "user.email=test@localhost", "commit", "-qm", "Seed")
    git(repo, "push", "-q", str(bare), "main")
    before = git(bare, "rev-parse", "main")
    publish("v0.10.0", remote=str(bare), dry_run=True)
    assert git(bare, "rev-parse", "main") == before
    publish("v0.10.0", remote=str(bare), dry_run=False)
    after = git(bare, "rev-parse", "main")
    archive = "Source/no-store-0.10.0.tar.gz"
    assert set(git(bare, "diff", "--name-only", before, after).splitlines()) == {CASK, archive}
    recipe = git(bare, "show", "main:" + CASK)
    blob = subprocess.check_output(["git", "-C", str(bare), "show", "main:" + archive])
    assert hashlib.sha256(blob).hexdigest() in recipe
    assert git(source, "rev-parse", "HEAD") in recipe
    assert 'version "0.10.0"' in recipe
    assert 'depends_on macos: :tahoe' in recipe
    local = Path(tmp) / "source.tar.gz"
    local.write_bytes(blob)
    with tarfile.open(local) as package:
        assert package.getmember("no-store-0.10.0/no-store").mode & 0o111
        assert "no-store-0.10.0/Sources/main.swift" in package.getnames()
    publish("0.10.0", remote=str(bare), dry_run=False)
    publish("0.8.1", remote=str(bare), dry_run=False)
    assert git(bare, "rev-parse", "main") == after
    if git(source, "rev-list", "--count", "HEAD") != "1":
        rejected(lambda: publish("0.10.0", remote=str(bare), revision="HEAD^", dry_run=False))
    assert git(bare, "rev-parse", "main") == after
    print("PASS: release preview, real local push, checksum, version ordering, duplicate and conflicting releases")
