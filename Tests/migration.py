"""Exercise the real preference migration with an isolated home and fake launchctl."""
import json
import os
from pathlib import Path
import plistlib
import subprocess
from tempfile import TemporaryDirectory


with TemporaryDirectory() as tmp:
    home = Path(tmp).resolve()
    mock = home / "launchctl"
    mock.write_text('#!/bin/sh\ncase "$1" in print) exit 1;; bootstrap) exit 0;; *) exit 2;; esac\n')
    mock.chmod(0o700)
    env = dict(os.environ, HOME=str(home), PATH=f"{home}:/usr/bin:/bin:/usr/sbin:/sbin")
    library = home / "Library"
    support = library / "Application Support"
    old = support / "no_store/exclusions.json"
    new = support / "no-store/exclusions.json"
    plist = library / "LaunchAgents/com.github.adlerjohn.no-store.plist"

    def run(action):
        return subprocess.check_output(["./no-store", action], env=env, text=True)

    folder = home / "Build Tree/fixtures"
    rules = json.dumps([str(folder)])
    old.parent.mkdir(parents=True)
    old.write_text(rules)
    run("install")
    assert new.read_text() == rules and not old.exists()
    assert run("exclusions").strip() == str(folder)
    assert plistlib.loads(plist.read_bytes())["ProgramArguments"] == [
        str(new.parent / "no-store"), str(home), str(new)]
    # A later install must not replace a newer configuration.
    old.parent.mkdir(exist_ok=True)
    old.write_text("[]")
    run("install")
    assert old.read_text() == "[]" and new.read_text() == rules
    run("uninstall")
    assert not plist.exists() and new.read_text() == rules
    print("PASS: existing exclusions migrated, newer rules preserved, login paths updated")
