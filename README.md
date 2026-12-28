# no_store

A Swift login agent for macOS that removes newly created Finder `.DS_Store` files from your home folder. It uses FSEvents, a two-second batching interval, and background dispatch queues. There is no polling, directory crawl, network access, scheduled wake, or sleep assertion. Finder can create the files before cleanup and may forget view settings in affected folders.

## Install

Use a normal user account in a macOS desktop session with Xcode Command Line Tools installed. The build uses Swift and Apple's frameworks. Tests and the installer use the supplied Python 3.

```sh
make test
make install
./agent status
python3 Tests/installed.py
```

Installation copies the executable into `~/Library/Application Support/no_store/` and registers `~/Library/LaunchAgents/com.github.adlerjohn.no-store.plist` for the current login and subsequent logins. The checkout is independent of the installed copy. Repeat `make install` to update it. No root access or Endpoint Security entitlement is needed.

macOS can request access separately for Documents, Desktop, and Downloads. Allow only folders you want cleaned. Each has its own queue so a pending permission dialog does not stop ordinary cleanup. If you decline, that location may retain files. A new build may prompt again. Check specific folders with `python3 Tests/installed.py "$HOME/Documents"`. This only creates temporary fixtures.

```sh
./agent stop       # pause until next login or manual start
./agent start      # resume after stopping
make uninstall     # unload and remove the installed executable and login item
```

## Scope and limits

* The service watches the home tree. It skips the top-level Library folder, hidden subdirectories, common package suffixes listed in [the source](Sources/main.swift), and files on other devices. Synced folders inside the watched tree can propagate deletions.
* Only regular, single-link files owned by the current user, named exactly `.DS_Store` with the eight-byte Finder store header and a creation time at or after launch qualify. A copied file with that header can qualify too. Files are unlinked directly. No backup or Trash copy is made.
* It checks the parent path for symlinks, opens relative to the directory descriptor, and rechecks the file identity before removal. This is a convenience tool for personal folders, not a security boundary against concurrent replacements.
* Existing files are left alone. A rapid recreation within 60 seconds can remain until another qualifying event. If an event is lost, the cooldown table fills, or a protected queue backs up, the agent favors skipping cleanup over scanning or repeated retries.
* For a narrower watch, stop the agent and run `.build/no_store /absolute/path/to/folder` in the foreground. End with Ctrl-C. Use only a directory you own.

## Measurements

Run `make benchmark` for a controlled comparison in disposable directories. The test harness uses snapshots around each workload. Its timers and synthetic writes are separate from the installed service. See [measurements and battery procedure](Benchmarks/README.md).
