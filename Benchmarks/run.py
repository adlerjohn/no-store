"""Compare identical workloads with and without a private watch process."""
import json
from pathlib import Path
import select
import subprocess as sp
from tempfile import TemporaryDirectory
from time import sleep, monotonic
import sys


def snapshot(pid):
    return json.loads(sp.check_output([".build/measure", str(pid)]))


def metrics(pid, start):
    end = snapshot(pid)
    return {k: round(v - start[k], 6) if k != "footprint_mib" else v
            for k, v in end.items()}


def trial(mode, enabled):
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        items = [root / str(i) for i in range(100)]
        for directory in items:
            directory.mkdir()
        proc = None
        try:
            if enabled:
                proc = sp.Popen([".build/no-store", root], stdout=sp.PIPE)
                assert select.select([proc.stdout], [], [], 10)[0]
                assert proc.stdout.readline() == b"ready\n"
                sleep(.25)
                initial = snapshot(proc.pid)
            start = monotonic()
            for directory in items:
                for i in range(30):
                    (directory / str(i)).write_bytes(b"x")
                if mode == "mixed":
                    (directory / ".DS_Store").write_bytes(b"\0\0\0\1Bud1" + bytes(4096))
            writer_ms = round((monotonic() - start) * 1000, 2)
            sleep(4)
            row = dict(mode=mode, enabled=enabled, writer_ms=writer_ms)
            if proc:
                row.update(metrics(proc.pid, initial))
            row["stores_left"] = sum((p / ".DS_Store").exists() for p in items)
            print(json.dumps(row), flush=True)
            assert row["stores_left"] == (100 if mode == "mixed" and not enabled else 0)
        finally:
            if proc:
                proc.terminate()
                proc.wait()


if __name__ == "__main__":
    if len(sys.argv) == 3:
        pid, seconds = map(int, sys.argv[1:])
        before = snapshot(pid)
        start = monotonic()
        sleep(seconds)
        print(json.dumps(dict(mode="installed", seconds=round(monotonic()-start, 2),
                              **metrics(pid, before))))
    else:
        for kind in ("ordinary", "mixed"):
            for on in (False, True, True, False, False, True):
                trial(kind, on)
