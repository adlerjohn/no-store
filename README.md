# no-store

A Swift login agent for macOS that removes newly created Finder `.DS_Store` files from your home folder. It uses FSEvents, a two-second batching interval, and background dispatch queues. There is no polling, directory crawl, network access, scheduled wake, or sleep assertion. Finder can create the files before cleanup and may forget view settings in affected folders.

## Install with Homebrew

Use your regular macOS account with Homebrew and the Xcode Command Line Tools installed. The [Homebrew tap](https://github.com/adlerjohn/homebrew-tap) is public. No GitHub sign-in is required.

```sh
brew install adlerjohn/tap/no-store
```

Homebrew adds the tap, builds the Swift executable locally, and starts the login agent. It runs now and at subsequent logins. Use your own account without sudo. macOS can request access to protected folders.

Check the job with `no-store status`. To pause cleanup for the current session use `no-store stop`. Resume with `no-store start`. These commands are optional.

### Uninstall

```sh
brew uninstall no-store
```

Homebrew stops the process and removes the login item, executable, and command. It keeps `~/Library/Application Support/no-store/exclusions.json` so a later installation can reuse your rules. To remove the tap too, run `brew untap adlerjohn/tap`.

### Upgrade

Run `brew update` followed by `brew upgrade no-store`. The cask registers the new executable automatically.

### Migrating from `no_store`

If you have the 0.2.0 cask, remove it and its old tap before installing the renamed package.

```sh
brew uninstall no_store
brew untap adlerjohn/no-store
brew install adlerjohn/tap/no-store
```

The installer moves your existing `exclusions.json` from `~/Library/Application Support/no_store/` into `~/Library/Application Support/no-store/` on first install. If the new location already has a file, it takes precedence and both files stay intact.

For the older 0.1.0 formula, run `brew services stop no_store` and `brew uninstall --formula no_store` in place of the first command. For a manual installation, run `make uninstall` from the original checkout before switching. The login label stays `com.github.adlerjohn.no-store`.

## Install from a source checkout

The alternative source installer uses the same login label and exclusion list. Choose one installation method. Run the build and tests from the repository root with the Xcode Command Line Tools installed.

```sh
make test
make install
./no-store status
python3 Tests/installed.py
```

Installation copies the executable into `~/Library/Application Support/no-store/` and registers `~/Library/LaunchAgents/com.github.adlerjohn.no-store.plist` for the current login and subsequent logins. The checkout is independent of the installed copy. Repeat `make install` to update it. No root access or Endpoint Security entitlement is needed.

macOS can request access separately for Documents, Desktop, and Downloads. Allow only folders you want cleaned. Each has its own queue so a pending permission dialog does not stop ordinary cleanup. If you decline, that location may retain files. A new build may prompt again. Check specific folders with `python3 Tests/installed.py "$HOME/Documents"`. This only creates temporary fixtures.

```sh
./no-store stop       # pause until next login or manual start
./no-store start      # resume after stopping
make uninstall        # unload and remove the installed executable and login item
```

## Exclude build or agent directories

After a Homebrew install, run these commands from any directory. For a source install, use `./no-store` from the checkout. Replace the example paths with your own.

```sh
no-store exclude "$HOME/Projects/compiler/build" "$HOME/Agent Work"
no-store exclusions
no-store include "$HOME/Projects/compiler/build"
```

Each exclusion covers that directory and every descendant. A rule for `build` leaves `build-other` alone. Paths may be absolute or relative to your working directory. Use directories inside your home folder. They may be created later. Existing symlinks resolve to their targets. Use literal paths, without wildcards.

The list is private to your account and persists across updates in `~/Library/Application Support/no-store/exclusions.json`. Changes restart the running agent to rebuild its event filters. A paused agent stays paused. Removing a rule restores cleanup for newly created files. Other matching rules, including excluded parent directories and built-in exclusions, still apply. The service never scans a previously excluded tree.

For heavy builds, put the busiest directories first. macOS supports up to eight native filters. The agent reserves one for `~/Library`, prioritizes user paths for the remaining seven, then uses spare slots for busy hidden folders such as `~/.codex`. All rules still prevent cleanup even if the native limit is reached. Extra paths may still generate events. Run `no-store exclusions` to list your own rules. Uninstalling preserves your preferences.

## Scope and limits

* The service watches the home tree. It skips the top-level Library folder, hidden subdirectories, common package suffixes listed in [the source](Sources/main.swift), and files on other devices. Synced folders inside the watched tree can propagate deletions.
* Only regular, single-link files owned by the current user, named exactly `.DS_Store` with the eight-byte Finder store header and a creation time at or after launch qualify. A copied file with that header can qualify too. Files are unlinked directly. No backup or Trash copy is made.
* It checks the parent path for symlinks, opens relative to the directory descriptor, and rechecks the file identity before removal. This is a convenience tool for personal folders, not a security boundary against concurrent replacements.
* Existing files are left alone. A rapid recreation within 60 seconds can remain until another qualifying event. If an event is lost, the cooldown table fills, or a protected queue backs up, the agent favors skipping cleanup over scanning or repeated retries.
* For a narrower watch, stop the agent and run `.build/no-store /absolute/path/to/folder` in the foreground. End with Ctrl-C. Use only a directory you own.

## Publishing a Homebrew release

Commit the source changes, then prepare a new version in a separate clone of [the tap](https://github.com/adlerjohn/homebrew-tap). The helper uses the source repository's HEAD by default. Supply `--revision` to pin a different commit.

```sh
python3 Tools/prepare_tap.py ../homebrew-tap 0.3.1
git -C ../homebrew-tap status --short
```

Review the generated cask and checksummed source archive. Publish both repositories. Keep published versions immutable. On a test account, verify that installation starts the service with `no-store status` and `python3 Tests/installed.py`. After uninstall, verify that `launchctl print "gui/$(id -u)/com.github.adlerjohn.no-store"` finds no job and the plist is gone. Repeat installation to confirm the directory rules survive.

## Measurements

Run `make benchmark` for a controlled comparison in disposable directories. The test harness uses snapshots around each workload. Its timers and synthetic writes are separate from the installed service. See [measurements and battery procedure](Benchmarks/README.md).
