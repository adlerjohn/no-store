"""Stage a pinned cask release in a local clone of homebrew-no-store."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

source = Path(__file__).resolve().parents[1]


def prepare(tap, version, ref):
    if not (tap / ".git").exists() or tap == source:
        raise SystemExit("Choose a separate homebrew-no-store checkout.")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", version):
        raise SystemExit("Use a numeric major.minor.patch version.")
    revision = subprocess.check_output(
        ["git", "rev-parse", "--verify", "--end-of-options", ref + "^{commit}"],
        cwd=source, text=True).strip()
    archive = subprocess.check_output([
        "git", "archive", "--format=tar.gz", f"--prefix=no_store-{version}/",
        revision, "--", "LICENSE", "Makefile", "Sources", "Tools/exclusions.py", "no_store"
    ], cwd=source)
    checksum = hashlib.sha256(archive).hexdigest()
    # Use the source in the authenticated tap. No credentials are needed at build time.
    recipe = f'''cask "no_store" do
  # adlerjohn/no_store source revision {revision}
  version "{version}"
  sha256 "{checksum}"

  url "file://#{{File.expand_path("../Source/no_store-#{{version}}.tar.gz", __dir__)}}"
  name "no_store"
  desc "Clean up new Finder .DS_Store files using macOS file system events"
  homepage "https://github.com/adlerjohn/no_store"

  installer script: {{
    executable: "no_store-#{{version}}/no_store",
    args:       ["cask-install"],
    sudo:       false,
  }}

  binary "no_store-#{{version}}/no_store"

  uninstall script: {{
    executable: "no_store-#{{version}}/no_store",
    args:       ["cask-uninstall"],
    sudo:       false,
  }}
end
'''
    (tap / "Source").mkdir(exist_ok=True)
    (tap / "Casks").mkdir(exist_ok=True)
    target = tap / "Source" / f"no_store-{version}.tar.gz"
    if target.exists() and target.read_bytes() != archive:
        raise SystemExit("This version already has different source. Bump the version.")
    target.write_bytes(archive)
    (tap / "Casks/no_store.rb").write_text(recipe)
    print(f"Prepared no_store {version} at {revision}. Review and commit the tap changes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tap", type=Path)
    parser.add_argument("version")
    parser.add_argument("--revision", default="HEAD")
    args = parser.parse_args()
    prepare(args.tap.resolve(), args.version, args.revision)
