"""Test protected-folder decisions without touching the real home or TCC."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import select
from subprocess import PIPE, Popen, run
from tempfile import TemporaryDirectory
from time import monotonic, sleep


def command(*args, success=True):
    result = run(["./no-store", *args], env=env, capture_output=True, text=True)
    assert (result.returncode == 0) == success, (args, result.stderr)
    return result.stdout.strip()


@contextmanager
def watching():
    with Popen([".build/no-store", home, config], stdout=PIPE) as proc:
        try:
            assert select.select([proc.stdout], [], [], 10)[0]
            assert proc.stdout.readline() == b"ready\n"
            yield
            assert proc.poll() is None
        finally:
            proc.terminate()


def store(folder):
    folder.mkdir(exist_ok=True, parents=True)
    path = folder / ".DS_Store"
    path.write_bytes(b"\x00\x00\x00\x01Bud1" + bytes(4096))
    return path


def wait_for(condition):
    deadline = monotonic() + 12
    while not condition():
        assert monotonic() < deadline, "Timed out waiting for FSEvents"
        sleep(0.1)


with TemporaryDirectory() as tmp:
    home = Path(tmp).resolve()
    mock = home / "launchctl"
    mock.write_text('#!/bin/sh\ncase "$1" in print) exit 1;; bootstrap) exit 0;; *) exit 2;; esac\n')
    mock.chmod(0o700)
    env = dict(os.environ, HOME=str(home), PATH=f"{home}:/usr/bin:/bin:/usr/sbin:/sbin")
    env.pop("NO_STORE_SKIP_PROTECTED", None)
    support = home / "Library/Application Support/no-store"
    config = support / "exclusions.json"
    # Fill the seven user slots. The eighth native slot is reserved for Library.
    command("exclude", *(home / str(i) for i in range(7)))
    before = config.read_bytes()
    assert len(json.loads(before)) == 7
    docs = home / "Documents"
    desktop = home / "Desktop"
    downloads = home / "Downloads"
    targets = [desktop, docs / "nested", downloads / "private"]
    locked = [docs, *targets]
    markers = [support / "denied-Desktop", support / "denied-Documents"]
    for folder in locked:
        folder.mkdir(parents=True, exist_ok=True)
    with watching():
        try:
            # Write + search allows the fixture writer but denies open(O_RDONLY).
            for folder in locked:
                folder.chmod(0o300)
            keep = [store(folder) for folder in targets]
            normal = store(home / "ordinary")
            wait_for(lambda: all(p.exists() for p in markers) and not normal.exists())
            assert all(p.stat().st_mode & 0o777 == 0o600 for p in markers)
        finally:
            for folder in locked:
                folder.chmod(0o700)
        assert command("skipped").splitlines() == ["Desktop", "Documents"]
        keep.append(store(docs / "later"))
        other = store(downloads / "public")
        wait_for(lambda: not other.exists())
        assert all(p.exists() for p in keep)

    # Emulate the previous version's uninstall and the next install in a fake home.
    command("install")
    command("uninstall")
    command("install")
    assert command("skipped").splitlines() == ["Desktop", "Documents"]
    assert command("exclusions").splitlines() == json.loads(before)
    with watching():
        keep = [store(docs / "after upgrade"), store(desktop / "new")]
        remove = [store(home / "Documents-other"), store(downloads / "after upgrade")]
        wait_for(lambda: not any(p.exists() for p in remove))
        assert all(p.exists() for p in keep)

    command("retry", "Documents", "../Desktop", success=False)
    assert all(p.exists() for p in markers)
    command("retry", "Documents")
    assert command("skipped") == "Desktop"
    with watching():
        clean = store(docs / "retried")
        keep = store(desktop / "still skipped")
        wait_for(lambda: not clean.exists())
        assert keep.exists()
    command("skip", "Downloads", "Documents")
    assert command("skipped").splitlines() == ["Desktop", "Documents", "Downloads"]
    command("retry", "Desktop", "Documents", "Downloads")
    assert command("skipped") == "No skipped protected folders."
    assert config.read_bytes() == before
    print("PASS: protected root denials, locked child, restart, reinstall, retry and full native filters")
