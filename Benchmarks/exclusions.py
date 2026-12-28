"""Compare concurrent watchers on identical simulated build traffic."""
import json
from pathlib import Path
import select
import subprocess
from tempfile import TemporaryDirectory
import time

from run import metrics, snapshot


with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve() / "watch"
    build = root / "build"
    build.mkdir(parents=True)
    config = root.parent / "config.json"
    config.write_text(json.dumps([str(build)]))
    watchers = {}
    try:
        for kind, args in (("control", []), ("excluded", [config])):
            proc = subprocess.Popen([".build/no_store", root, *args], stdout=subprocess.PIPE)
            watchers[kind] = proc
            assert select.select([proc.stdout], [], [], 10)[0]
            assert proc.stdout.readline() == b"ready\n"
        time.sleep(2.5)
        for trial in range(3):
            start = {k: snapshot(p.pid) for k, p in watchers.items()}
            for j in range(3000):
                (build / f"{trial}_{j}.o").write_bytes(b"x")
            time.sleep(3)
            print(json.dumps({k: metrics(p.pid, start[k]) for k, p in watchers.items()}))
    finally:
        for proc in watchers.values():
            proc.terminate()
            proc.wait()
