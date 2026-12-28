"""Verify the login agent with private, newly created test directories."""
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep

for base in (sys.argv[1:] or [Path.home()]):
    with TemporaryDirectory(prefix="no-store_check_", dir=base) as tmp:
        path = Path(tmp) / ".DS_Store"
        sibling = Path(tmp) / "keep"
        sibling.write_bytes(b"keep")
        start = monotonic()
        path.write_bytes(b"\0\0\0\1Bud1" + bytes(4096))
        while path.exists() and monotonic() - start < 10:
            sleep(.05)
        print(base, "remaining" if path.exists() else "removed",
              round(monotonic()-start, 2), "seconds", flush=True)
        assert not path.exists() and sibling.read_bytes() == b"keep"
