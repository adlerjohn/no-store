"""Run the cask entry point with a private home and inspect state at bootstrap."""
import os
from pathlib import Path
from subprocess import check_output
from tempfile import TemporaryDirectory


with TemporaryDirectory() as tmp:
    home = Path(tmp).resolve()
    support = home / "Library/Application Support/no-store"
    config = support / "exclusions.json"
    snapshot = home / "at-bootstrap"
    mock = home / "launchctl"
    mock.write_text("""#!/bin/sh
case "$1" in
    print) exit 1 ;;
    bootstrap)
        : > "$HOME/at-bootstrap"
        for name in Desktop Documents Downloads; do
            if test -f "$HOME/Library/Application Support/no-store/denied-$name"; then
                echo "$name" >> "$HOME/at-bootstrap"
            fi
        done ;;
    *) exit 2 ;;
esac
""")
    mock.chmod(0o700)
    env = dict(os.environ, HOME=str(home), PATH=f"{home}:/usr/bin:/bin:/usr/sbin:/sbin")
    for key in ("NO_STORE_SKIP_PROTECTED", "HOMEBREW_NO_STORE_SKIP_PROTECTED"):
        env.pop(key, None)

    def run(*args, **options):
        return check_output(["./no-store", *args], env={**env, **options}, text=True)

    def install(expected, **options):
        snapshot.unlink(missing_ok=True)
        run("cask-install", **options)
        assert snapshot.read_text().splitlines() == expected
        assert run("skipped").splitlines() == (expected or ["No skipped protected folders."])

    folders = ["Desktop", "Documents", "Downloads"]
    install([])
    install([], HOMEBREW_NO_STORE_SKIP_PROTECTED="0")
    install(folders, HOMEBREW_NO_STORE_SKIP_PROTECTED="1")
    assert not config.exists()
    assert not any((home / name).exists() for name in folders)
    assert all((support / ("denied-" + name)).stat().st_mode & 0o777 == 0o600
               for name in folders)

    run("retry", "Documents")
    run("exclude", home / "build")
    rules = config.read_bytes()
    run("cask-uninstall")
    install(["Desktop", "Downloads"])
    install(["Desktop", "Downloads"], HOMEBREW_NO_STORE_SKIP_PROTECTED="0")
    install(folders, NO_STORE_SKIP_PROTECTED="1")
    install(folders, HOMEBREW_NO_STORE_SKIP_PROTECTED="1")
    assert config.read_bytes() == rules
    run("cask-uninstall")
    run("retry", *folders)
    run("install", NO_STORE_SKIP_PROTECTED="1")
    assert snapshot.read_text().splitlines() == folders
    run("uninstall")
    print("PASS: cask opt-in before launch, defaults, retry, reinstall and independent exclusions")
