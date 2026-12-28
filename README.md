# no_store

A Swift login agent for macOS that removes newly created Finder `.DS_Store` files from your home folder. It uses FSEvents, a two-second batching interval, and background dispatch queues. There is no polling, directory crawl, network access, scheduled wake, or sleep assertion. Finder can create the files before cleanup and may forget view settings in affected folders.

## Install with Homebrew

Use your regular macOS account with Homebrew and the Xcode Command Line Tools installed. The [Homebrew tap](https://github.com/adlerjohn/homebrew-no-store) is public. No GitHub sign-in is required.

```sh
brew install adlerjohn/no-store/no_store
```

Homebrew adds the tap, builds the Swift executable locally, and starts the login agent. It runs now and at subsequent logins. Use your own account without sudo. macOS can request access to protected folders.

Check the job with `no_store status`. To pause cleanup for the current session use `no_store stop`. Resume with `no_store start`. These commands are optional.

### Uninstall

```sh
brew uninstall no_store
```

Homebrew stops the process and removes the login item, executable, and command. It keeps `~/Library/Application Support/no_store/exclusions.json` so a later installation can reuse your rules. To remove the tap too, run `brew untap adlerjohn/no-store`.

### Upgrade

Run `brew update` followed by `brew upgrade no_store`. The cask registers the new executable automatically.

### One-time migration from earlier installs

The 0.1.0 formula used Homebrew Services. Remove that version before installing the cask. If you already have the cask, skip this step.

```sh
brew services stop no_store
brew uninstall --formula no_store
brew install adlerjohn/no-store/no_store
```

If the old tap pointed directly at `no_store.git`, run `brew untap adlerjohn/no-store` after uninstalling and before the new install. For a manual source installation, run `make uninstall` from its checkout before switching. Exclusions are preserved.

## Install from a source checkout

The alternative source installer uses the same login label and exclusion list. Choose one installation method. Run the build and tests from the repository root with the Xcode Command Line Tools installed.

```sh
make test
make install
./no_store status
python3 Tests/installed.py
```

Installation copies the executable into `~/Library/Application Support/no_store/` and registers `~/Library/LaunchAgents/com.github.adlerjohn.no-store.plist` for the current login and subsequent logins. The checkout is independent of the installed copy. Repeat `make install` to update it. No root access or Endpoint Security entitlement is needed.

macOS can request access separately for Documents, Desktop, and Downloads. Allow only folders you want cleaned. Each has its own queue so a pending permission dialog does not stop ordinary cleanup. If you decline, that location may retain files. A new build may prompt again. Check specific folders with `python3 Tests/installed.py "$HOME/Documents"`. This only creates temporary fixtures.

```sh
./no_store stop       # pause until next login or manual start
./no_store start      # resume after stopping
make uninstall        # unload and remove the installed executable and login item
```

## Exclude build or agent directories

After a Homebrew install, run these commands from any directory. For a source install, use `./no_store` from the checkout. Replace the example paths with your own.

```sh
no_store exclude "$HOME/Projects/compiler/build" "$HOME/Agent Work"
no_store exclusions
no_store include "$HOME/Projects/compiler/build"
```

Each exclusion covers that directory and every descendant. A rule for `build` leaves `build-other` alone. Paths may be absolute or relative to your working directory. Use directories inside your home folder. They may be created later. Existing symlinks resolve to their targets. Use literal paths, without wildcards.

The list is private to your account and persists across updates in `~/Library/Application Support/no_store/exclusions.json`. Changes restart the running agent to rebuild its event filters. A paused agent stays paused. Removing a rule restores cleanup for newly created files. Other matching rules, including excluded parent directories and built-in exclusions, still apply. The service never scans a previously excluded tree.

For heavy builds, put the busiest directories first. macOS supports up to eight native filters. The agent reserves one for `~/Library`, prioritizes user paths for the remaining seven, then uses spare slots for busy hidden folders such as `~/.codex`. All rules still prevent cleanup even if the native limit is reached. Extra paths may still generate events. Run `no_store exclusions` to list your own rules. Uninstalling preserves your preferences.

## Scope and limits

* The service watches the home tree. It skips the top-level Library folder, hidden subdirectories, common package suffixes listed in [the source](Sources/main.swift), and files on other devices. Synced folders inside the watched tree can propagate deletions.
* Only regular, single-link files owned by the current user, named exactly `.DS_Store` with the eight-byte Finder store header and a creation time at or after launch qualify. A copied file with that header can qualify too. Files are unlinked directly. No backup or Trash copy is made.
* It checks the parent path for symlinks, opens relative to the directory descriptor, and rechecks the file identity before removal. This is a convenience tool for personal folders, not a security boundary against concurrent replacements.
* Existing files are left alone. A rapid recreation within 60 seconds can remain until another qualifying event. If an event is lost, the cooldown table fills, or a protected queue backs up, the agent favors skipping cleanup over scanning or repeated retries.
* For a narrower watch, stop the agent and run `.build/no_store /absolute/path/to/folder` in the foreground. End with Ctrl-C. Use only a directory you own.

## Publishing a Homebrew release

Commit the source changes, then prepare a new version in a separate clone of [the tap](https://github.com/adlerjohn/homebrew-no-store). The helper uses the source repository's HEAD by default. Supply `--revision` to pin a different commit.

```sh
python3 Tools/prepare_tap.py ../homebrew-no-store 0.2.1
git -C ../homebrew-no-store status --short
```

Review the generated cask and checksummed source archive. Publish both repositories. Keep published versions immutable. On a test account, verify that installation starts the service with `no_store status` and `python3 Tests/installed.py`. After uninstall, verify that `launchctl print "gui/$(id -u)/com.github.adlerjohn.no-store"` finds no job and the plist is gone. Repeat installation to confirm the directory rules survive.

## Measurements

Run `make benchmark` for a controlled comparison in disposable directories. The test harness uses snapshots around each workload. Its timers and synthetic writes are separate from the installed service. See [measurements and battery procedure](Benchmarks/README.md).
