"""Check native, overflow, and command-line exclusions on a real FSEvents stream."""
from pathlib import Path
import json
import os
from subprocess import run, PIPE, Popen
from tempfile import TemporaryDirectory
from time import monotonic, sleep
import select

agent = Path("agent").resolve()
binary = Path(".build/no_store").resolve()
data = b"\x00\x00\x00\x01Bud1" + bytes(4096)


def store(directory):
    directory.mkdir(parents=True, exist_ok=True)
    file = directory / ".DS_Store"
    file.write_bytes(data)
    return file


def command(*args, success=True):
    # Use the helper directly with a disposable HOME. Never touch the live job.
    result = run(["/usr/bin/python3", agent.parent / "Tools/exclusions.py",
                  config, project, *args], env=dict(os.environ, HOME=str(root)),
                 capture_output=True, text=True)
    assert (result.returncode == 0) == success, (args, result.stderr)
    return result.stdout


with TemporaryDirectory() as tmp:
    root = Path(tmp).resolve() / "home"
    project = root / "my project"
    project.mkdir(parents=True)
    config = Path(tmp) / "exclusions.json"
    build = project / "build"
    build.mkdir()
    (project / "alias").symlink_to(build)
    command("exclude", "..", success=False)
    command("exclude", "build", "../..", success=False)
    assert not config.exists()
    command("exclude", "build/", "./alias", "a/../build", *[f"pending{i}" for i in range(7)],
            root / "Documents/résumé")
    assert command("exclude", "build").strip() == "Exclusions unchanged."
    assert len(command("exclusions").splitlines()) == 9
    assert command("exclusions").splitlines()[0] == str(build)
    command("include", "pending4")
    command("include", "unknown", success=False)
    assert len(json.loads(config.read_text())) == 8
    with Popen([binary, root, config], stdout=PIPE) as proc:
        try:
            assert select.select([proc.stdout], [], [], 10)[0]
            assert proc.stdout.readline() == b"ready\n"
            keep = [store(build), store(build / "nested"), store(project / "pending6"),
                    store(root / "Documents/résumé/agent")]
            remove = [store(project / "build-other"), store(project / "pending4"),
                      store(root / "Documents/résumé2"), store(project)]
            deadline = monotonic() + 10
            while any(p.exists() for p in remove) and monotonic() < deadline:
                sleep(.1)
            assert not any(p.exists() for p in remove), [p for p in remove if p.exists()]
            sleep(2.5)
            assert all(p.read_bytes() == data for p in keep)
            assert proc.poll() is None
        finally:
            proc.terminate()
    for invalid in ('bad', '["/"]', json.dumps([str(root) + "/../escape"])):
        config.write_text(invalid)
        assert run([binary, root, config], capture_output=True, timeout=5).returncode == 1
    print("PASS: CLI edits, normalization, future paths, nested trees, sibling boundaries, overflow, invalid config")
