"""Exercise a real stream using disposable files on the local filesystem."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from subprocess import Popen, PIPE
from time import sleep, monotonic
import select

store = ".DS_Store"
data = b"\x00\x00\x00\x01Bud1" + bytes(4096)


def put(root, folder, contents=data):
    path = root / folder / store
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(contents)
    return path


with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve() / "watch"
    old = put(root, "old")
    with Popen([".build/no-store", root], stdout=PIPE) as agent:
        try:
            assert select.select([agent.stdout], [], [], 10)[0]
            assert agent.stdout.readline() == b"ready\n"
            old.touch()
            protect = [old, put(root, "Library/db"), put(root, ".private"),
                       put(root, "sample.app/Contents"), put(root, "../outside"),
                       put(root, "user-data", b"important user data")]
            (root / "link").mkdir()
            link = root / "link" / store
            link.symlink_to(protect[-2])
            hard = put(root, "hard")
            os.link(hard, root / "second-link")
            directory = root / "directory" / store
            directory.mkdir(parents=True)
            first = put(root, "ordinary")
            second = put(root, "résumé/sub folder")
            protected = [put(root, f) for f in ("Documents", "Desktop", "Downloads")]
            staged = root / "temp"
            staged.write_bytes(data)
            target = root / store
            staged.rename(target)
            deadline = monotonic() + 10
            while any(p.exists() for p in [first, second, target] + protected) and monotonic() < deadline:
                sleep(.1)
            assert not any(p.exists() for p in [first, second, target] + protected), [(p,p.exists()) for p in (first,second,target)]
            first.write_bytes(data)
            sleep(3)
            assert first.exists(), "cooldown failed"
            assert all(p.exists() for p in protect + [hard])
            assert directory.is_dir() and link.is_symlink()
            assert agent.poll() is None
            print("PASS: create, rename, Unicode paths, existing files, exclusions, links, signature and cooldown")
        finally:
            agent.terminate()
