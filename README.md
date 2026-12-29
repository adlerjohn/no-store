# no-store

A Swift login agent for macOS that removes newly created Finder `.DS_Store` files from your home folder. It uses FSEvents, a two-second batching interval, and background dispatch queues. There is no idle polling, directory crawl, network access, scheduled wake, or sleep assertion. Finder can create the files before cleanup and may forget view settings in affected folders.

## Install with Homebrew

Use your regular macOS account with Homebrew and the Xcode Command Line Tools installed. The open-file guard in the updated source requires macOS 26 or later and a matching SDK. The [Homebrew tap](https://github.com/adlerjohn/homebrew-tap) is public. No GitHub sign-in is required.

```sh
brew install adlerjohn/tap/no-store
```

Homebrew adds the tap, builds the Swift executable locally, and starts the login agent. It runs now and at subsequent logins. Use your own account without sudo. macOS can request access to protected folders.

Check the job with `no-store status`. To pause cleanup for the current session use `no-store stop`. Resume with `no-store start`. These commands are optional.

### Unattended installation

Starting with the first release after 0.3.1, use this command to skip Desktop, Documents, and Downloads before the agent starts. The LaunchAgent still needs a graphical login session.

```sh
HOMEBREW_NO_STORE_SKIP_PROTECTED=1 brew install adlerjohn/tap/no-store
```

Keep the `HOMEBREW_` prefix. Homebrew filters out `NO_STORE_SKIP_PROTECTED` before the cask runs. Only `1` enables the option. Omitting it or setting it to `0` preserves existing choices. Skips persist across upgrades and use none of the eight native filters. Check them with `no-store skipped` or resume a folder with `no-store retry Documents`.

### Uninstall

```sh
brew uninstall no-store
```

Homebrew stops the process and removes the login item, executable, and command. It keeps your settings in `~/Library/Application Support/no-store/` so a later installation can reuse them.

If you no longer use any utilities from this tap, you can remove it too.

```sh
brew untap adlerjohn/tap
```

### Upgrade

Run `brew update` followed by `brew upgrade no-store`. The cask registers the new executable automatically.

## Install from a source checkout

The alternative source installer uses the same login label and exclusion list. Choose one installation method. Run the build and tests from the repository root with the Xcode Command Line Tools installed.

```sh
make test
make install
./no-store status
python3 Tests/installed.py
```

For an unattended source install, use `NO_STORE_SKIP_PROTECTED=1 make install` in place of `make install`.

Installation copies the executable into `~/Library/Application Support/no-store/` and registers `~/Library/LaunchAgents/com.github.adlerjohn.no-store.plist` for the current login and subsequent logins. The checkout is independent of the installed copy. Repeat `make install` to update it. No root access or Endpoint Security entitlement is needed.

```sh
./no-store stop       # pause until next login or manual start
./no-store start      # resume after stopping
make uninstall        # unload and remove the installed executable and login item
```

## Protected folders

macOS may ask separately for access to Desktop, Documents, and Downloads. Each has its own queue so a pending dialog doesn't block cleanup elsewhere. If access to a protected folder is denied, no-store remembers that choice and skips the entire folder before opening it again, including after a Homebrew upgrade. A locked file or subfolder alone won't disable the rest of the folder.

The agent saves an empty file such as `denied-Documents` in `~/Library/Application Support/no-store/`. These markers survive reinstalls, leave `exclusions.json` unchanged, and use none of the eight native event filters. macOS can still send events for skipped folders.

Version 0.3.1 and earlier didn't save denials, so the first upgrade with this feature may prompt once per folder. The commands below are available in the updated source. For a source checkout, use `./no-store` in place of `no-store`.

```sh
no-store skipped          # list remembered folders
no-store skip Documents   # skip without waiting for a prompt
no-store retry Documents  # forget the skip and try on the next matching event
```

Use the names `Desktop`, `Documents`, or `Downloads`. These commands only control no-store. If you want to resume cleanup after denying access, allow the folder in **System Settings → Privacy & Security → Files and Folders**, then run `no-store retry` with the folder name. If access is still denied, the agent will remember it again.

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

## Open and recreated files

If Finder or another app has the file open for reading or writing, macOS refuses the deletion through [`AT_NODELETEBUSY`](https://github.com/apple-oss-distributions/xnu/blob/main/bsd/man/man2/unlink.2). The agent releases its own reader before that check. A busy file gets up to ten retries with increasing delays over about 16 minutes. Each retry reopens the directory and repeats the safety checks. A file still busy after the last retry remains until another qualifying event.

If Finder recreates a file during the 60 seconds after cleanup, the agent schedules one follow-up at the end of that interval. Repeated events share a single pending check per directory. If Finder immediately restores the file again after a successful follow-up, the agent ignores events for that directory for another 60 seconds to break the loop. The file may then remain until a later event.

## Scope and limits

* The service watches the home tree. It skips the top-level Library folder, hidden subdirectories, common package suffixes listed in [the source](Sources/main.swift), and files on other devices. Synced folders inside the watched tree can propagate deletions.
* Only regular, single-link files owned by the current user, named exactly `.DS_Store` with the eight-byte Finder store header and a creation time at or after launch qualify. A copied file with that header can qualify too. Files are unlinked directly. No backup or Trash copy is made.
* It checks the parent path for symlinks, opens relative to the directory descriptor, and rechecks the file identity before removal. This is a convenience tool for personal folders, not a security boundary against concurrent replacements.
* Existing files are left alone. Each worker tracks at most 4,096 recent removals and 256 pending retries. Lost events, full tables, or a backed-up protected queue can leave files behind.
* For a narrower watch, stop the agent and run `.build/no-store /absolute/path/to/folder` in the foreground. End with Ctrl-C. Use only a directory you own.

## Publishing a Homebrew release

Push the release commit to `main` first, then push one new stable tag. For example, to release version 0.3.1 from a clean, up-to-date main branch, run

```sh
git tag -a v0.3.1 -m "Release 0.3.1"
git push origin v0.3.1
```

The [Release to Homebrew workflow](https://github.com/adlerjohn/no-store/actions/workflows/homebrew.yml) accepts `vX.Y.Z` or `X.Y.Z` without leading zeros. Prerelease tags are ignored. The tagged commit must be on the history of `main` and include the workflow. No GitHub Release object is needed.

The workflow checks the tag, runs `make test` on macOS and builds a checksummed source archive from the exact commit. It pushes only the versioned archive and `Casks/no-store.rb` to [the tap](https://github.com/adlerjohn/homebrew-tap). Older versions are skipped. Repeating the same release is harmless. A conflicting commit for the currently published version fails. Never move a published tag.

For a preview, select **Run workflow** on `main` and enter a version newer than the published one. This runs the same tests and a Git push with `--dry-run`. It does not create a tag or update the tap. For a transient failure on a real tag, rerun the original push workflow from Actions.

The `homebrew` Actions environment holds `HOMEBREW_TAP_DEPLOY_KEY`. Its matching write-enabled SSH deploy key is attached only to `adlerjohn/homebrew-tap`. To revoke access, remove the deploy key from the tap and delete the environment secret. The key can write to the entire tap, so review workflow changes and restrict who can push release tags.

## Measurements

Run `make benchmark` for a controlled comparison in disposable directories. The test harness uses snapshots around each workload. Its timers and synthetic writes are separate from the installed service. See [measurements and battery procedure](Benchmarks/README.md).
