"""Exercise real macOS open handles and the production 60-second cooldown."""
from contextlib import ExitStack
from pathlib import Path
import select
from subprocess import PIPE, Popen
from tempfile import TemporaryDirectory
from time import monotonic, sleep

data = b"\0\0\0\1Bud1" + bytes(4096)


def put(folder):
    directory = root / folder
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / ".DS_Store"
    path.write_bytes(data)
    return path


def wait_removed(paths, timeout):
    deadline = monotonic() + timeout
    while any(path.exists() for path in paths):
        assert agent.poll() is None
        assert monotonic() < deadline, [path for path in paths if path.exists()]
        sleep(0.05)


with TemporaryDirectory() as tmp, ExitStack() as stack:
    root = Path(tmp).resolve()
    agent = stack.enter_context(Popen([".build/no-store", root], stdout=PIPE))
    stack.callback(agent.terminate)
    assert select.select([agent.stdout], [], [], 10)[0]
    assert agent.stdout.readline() == b"ready\n"

    readers = put("readers")
    writer = put("Desktop/writer")
    replaced = put("replacement")
    with readers.open("rb") as first, readers.open("rb") as second, \
            writer.open("ab", buffering=0) as out, replaced.open("rb") as old:
        normal = put("ordinary")
        restored = put("Documents/recreated")
        wait_removed([normal, restored], 12)
        start = monotonic()
        normal.write_bytes(data)
        restored.write_bytes(data)
        # Hold a reader through both the cooldown and the first follow-up.
        held = stack.enter_context(restored.open("rb"))
        sleep(3.5)
        assert all(p.exists() for p in [normal, restored, writer, readers, replaced])
        first.close()
        out.write(b"still writing")
        replacement = root / "new"
        replacement.write_bytes(b"unrelated data")
        replacement.replace(replaced)
        sleep(4)
        assert readers.exists() and writer.exists() and normal.exists()
        assert second.read(8) == data[:8]
    # Closing the final read handle doesn't necessarily generate a new event.
    wait_removed([readers, writer], 20)
    assert replaced.read_bytes() == b"unrelated data"
    print("PASS: open readers and writer survived cleanup; closed files removed; replacement preserved", flush=True)

    sleep(max(0, start + 50 - monotonic()))
    assert normal.exists() and restored.exists()
    wait_removed([normal], 32)
    print("Recreated file removed after", round(monotonic() - start, 2), "seconds", flush=True)
    assert restored.exists()
    normal.write_bytes(data)
    sleep(3)
    assert restored.exists()
    held.close()
    wait_removed([restored], 32)
    assert normal.exists() and replaced.read_bytes() == b"unrelated data"
    assert agent.poll() is None
    print("PASS: cooldown follow-up without a new event, busy follow-up, and quiet second cooldown")
