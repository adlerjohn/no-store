"""Stage a pinned cask release in a local clone of homebrew-tap."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

source = Path(__file__).resolve().parents[1]


def prepare(tap, version, ref):
    if not (tap / ".git").exists() or tap == source:
        raise SystemExit("Choose a separate homebrew-tap checkout.")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise SystemExit("Use a numeric major.minor.patch version.")
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
        cwd=source, text=True).strip()
    archive = subprocess.check_output([
        "git", "archive", "--format=tar.gz", f"--prefix=no-store-{version}/",
        revision, "--", "LICENSE", "Makefile", "Sources", "Tools/exclusions.py", "no-store"
    ], cwd=source)
    checksum = hashlib.sha256(archive).hexdigest()
    # The tap carries the exact source snapshot used for this release.
    recipe = f'''cask "no-store" do
  # adlerjohn/no-store source revision {revision}
  version "{version}"
  sha256 "{checksum}"

  url "file://#{{File.expand_path("../Source/no-store-#{{version}}.tar.gz", __dir__)}}"
  name "no-store"
  desc "Clean up new Finder .DS_Store files using macOS file system events"
  homepage "https://github.com/adlerjohn/no-store"

  depends_on macos: :tahoe

  installer script: {{
    executable: "no-store-#{{version}}/no-store",
    args:       ["cask-install"],
    sudo:       false,
  }}

  binary "no-store-#{{version}}/no-store"

  uninstall script: {{
    executable: "no-store-#{{version}}/no-store",
    args:       ["cask-uninstall"],
    sudo:       false,
  }}
end
'''
    (tap / "Source").mkdir(exist_ok=True)
    (tap / "Casks").mkdir(exist_ok=True)
    target = tap / "Source" / f"no-store-{version}.tar.gz"
    if target.exists() and target.read_bytes() != archive:
        raise SystemExit("This version already has different source. Bump the version.")
    target.write_bytes(archive)
    (tap / "Casks/no-store.rb").write_text(recipe)
    print(f"Prepared no-store {version} at {revision}. Review and commit the tap changes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tap", type=Path)
    parser.add_argument("version")
    parser.add_argument("--revision", default="HEAD")
    args = parser.parse_args()
    prepare(args.tap.resolve(), args.version, args.revision)
