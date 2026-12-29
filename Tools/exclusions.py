"""Manage user exclusions and the separate protected-folder skip markers."""
import fcntl
import json
import os
from pathlib import Path
import sys
import tempfile


def protected_folders(directory, action, args):
    names = ("Desktop", "Documents", "Downloads")
    markers = {name: directory / ("denied-" + name) for name in names}
    if (action == "skipped") == bool(args) or any(name not in markers for name in args):
        raise ValueError("Usage: no-store skipped | skip NAME... | retry NAME... "
                         "(Desktop, Documents, Downloads)")
    if action == "skipped":
        print("\n".join(name for name, path in markers.items() if path.exists())
              or "No skipped protected folders.")
        return
    changed = False
    for name in args:
        path = markers[name]
        if action == "skip":
            try:
                path.touch(mode=0o600, exist_ok=False)
            except FileExistsError:
                continue
        else:
            try:
                path.unlink()
            except FileNotFoundError:
                continue
        changed = True
    print("changed" if changed else "Skipped folders unchanged.")


def update(root, config, cwd, action, args):
    # Serialize concurrent edits across build and agent scripts. Never lock the
    # config file itself, since os.replace swaps out its inode.
    with (config.parent / "exclusions.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if action in ("skipped", "skip", "retry"):
            return protected_folders(config.parent, action, args)
        if (action == "exclusions") == bool(args):
            raise ValueError("Usage: no-store exclude DIR... | include DIR... | exclusions")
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
