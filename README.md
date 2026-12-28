# no_store

A Swift login agent for macOS that removes newly created Finder `.DS_Store` files from your home folder. It uses FSEvents, a two-second batching interval, and background dispatch queues. There is no polling, directory crawl, network access, scheduled wake, or sleep assertion. Finder can create the files before cleanup and may forget view settings in affected folders.

## Install with Homebrew

Use your regular macOS login, with Homebrew and the Xcode Command Line Tools installed. Git must have read access to this private repository. If you previously used `make install`, run `make uninstall` from that checkout before starting the Homebrew service. This preserves your directory exclusions.

```sh
brew tap adlerjohn/no-store https://github.com/adlerjohn/no_store.git
brew install adlerjohn/no-store/no_store
brew services start no_store
no_store status
```

The tap is the existing source repository. Homebrew builds the pinned Swift revision from the local tap. No additional GitHub download is needed. Starting the service registers it for future logins. Run these commands without sudo.

To upgrade a running installation, use the following commands.

```sh
brew update
brew upgrade no_store
brew services restart no_store
```

To uninstall, first unregister the login service. The exclusions file stays in your account.

```sh
brew services stop no_store
brew uninstall no_store
```

Optionally remove the tap with `brew untap adlerjohn/no-store`. Use `brew test no_store` to check an installed package.

Homebrew also installs the `no_store` command on your PATH. Use `no_store status` to check the login job, or `no_store stop` and `no_store start` to control it through Homebrew. macOS may ask for folder access again when you change builds.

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

## Updating the Homebrew formula

Commit source changes before updating [the formula](Formula/no_store.rb). Use the full source commit ID from `git rev-parse HEAD` for its Git revision and increment its version. Publish the formula in a subsequent commit on main so the source revision is available in the tap. Test with `brew update`, `brew upgrade no_store` and `brew test no_store`.

## Measurements

Run `make benchmark` for a controlled comparison in disposable directories. The test harness uses snapshots around each workload. Its timers and synthetic writes are separate from the installed service. See [measurements and battery procedure](Benchmarks/README.md).
