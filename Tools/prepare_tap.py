"""Stage a pinned source release in a local clone of homebrew-no-store."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess

source = Path(__file__).resolve().parents[1]


def prepare(tap):
    if not (tap / ".git").exists() or tap == source:
        raise SystemExit("Choose a separate homebrew-no-store checkout.")
    formula = (source / "Formula/no_store.rb").read_text()
    version = re.search(r'^  version "([0-9.]+)"$', formula, re.M)[1]
    revision = re.search(r'revision: "([a-f0-9]+)"$', formula, re.M)[1]
    # Include only the files needed to build and run the release.
    archive = subprocess.check_output([
        "git", "archive", "--format=tar.gz", f"--prefix=no_store-{version}/",
        revision, "--", "LICENSE", "Makefile", "Sources", "Tools/exclusions.py", "no_store"
    ], cwd=source)
    filename = f"no_store-{version}.tar.gz"
    checksum = hashlib.sha256(archive).hexdigest()
    # An authenticated tap clone supplies both the recipe and its source.
    # Preserve the original formula's install, service and test blocks.
    header = formula[:formula.index("\n", formula.index("  homepage ")) + 1]
    body = formula[formula.index("  depends_on"):]
    recipe = (header + f"  # adlerjohn/no_store source revision {revision}\n"
              + '  url "file://#{File.expand_path("../Source/' + filename + '", __dir__)}"\n'
              + f'  sha256 "{checksum}"\n'
              + '  license "Apache-2.0"\n\n' + body)
    (tap / "Source").mkdir(exist_ok=True)
    (tap / "Formula").mkdir(exist_ok=True)
    (tap / "Source" / filename).write_bytes(archive)
    (tap / "Formula/no_store.rb").write_text(recipe)
    print(f"Prepared no_store {version} at {revision}. Review and commit the tap changes.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tap", type=Path)
    prepare(parser.parse_args().tap.resolve())
