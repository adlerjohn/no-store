"""Manage the login agent's ordered, per-user exclusion list."""
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile


def update(root, config, cwd, action, args):
    if (action == "exclusions") == bool(args):
        raise ValueError("Usage: ./no_store exclude DIR... | include DIR... | exclusions")
    # Serialize concurrent edits across build and agent scripts. Never lock the
    # config file itself, since os.replace swaps out its inode.
    with (config.parent / "exclusions.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        paths = json.loads(config.read_text()) if config.exists() else []
        if not isinstance(paths, list) or not all(isinstance(p, str) for p in paths):
            raise ValueError("Expected a JSON array of directory paths")
        if action == "exclusions":
            print("\n".join(paths) or "No user exclusions.")
            return
        previous = paths.copy()
        for arg in args:
            if not arg:
                raise ValueError("Empty directory argument")
            path = (cwd / Path(arg).expanduser()).resolve()
            if root not in path.parents:
                raise ValueError(f"Choose a directory inside {root}: {path}")
            if action == "exclude":
                if path.exists() and not path.is_dir():
                    raise ValueError(f"Expected a directory: {path}")
                if str(path) not in paths:
                    paths.append(str(path))
            elif str(path) in paths:
                paths.remove(str(path))
            else:
                raise ValueError(f"No matching exclusion: {path}")
        if paths == previous:
            print("Exclusions unchanged.")
            return
        with tempfile.NamedTemporaryFile(mode="w", dir=config.parent, delete=False) as out:
            temp = Path(out.name)
            json.dump(paths, out, indent=2)
            out.write("\n")
        try:
            os.replace(temp, config)
            print("changed")
        finally:
            temp.unlink(missing_ok=True)


if __name__ == "__main__":
    try:
        update(Path.home().resolve(), Path(sys.argv[1]), Path(sys.argv[2]),
               sys.argv[3], sys.argv[4:])
    except (OSError, ValueError, RuntimeError) as error:
        sys.exit(str(error))
