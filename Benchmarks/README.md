# Performance measurements

Test environment was an Apple M2 virtual machine running macOS 27.3.1 on AC power. It exposed no battery. These numbers measure process activity and cannot predict watt-hours or minutes of battery life.

## Awake workloads

The optimized Swift build watched a disposable directory outside the login agent's watch root. For each workload, a Python writer used identical file counts and a separate watcher was off, on, on, off, off, then on. Each trial used 100 subdirectories, 30 ordinary one-byte files per directory, and a four-second grace period after the writes. Mixed trials also created a 4,104-byte synthetic store in every directory. All 300 stores remained in control runs and all 300 were removed in enabled runs.

| Per trial, medians of three | Ordinary | Mixed |
|---|---:|---:|
| Watcher CPU time | 5.56 ms | 27.85 ms |
| Watcher physical footprint at end | 1.72 MiB | 1.81 MiB |
| Writer elapsed time, off | 391.59 ms | 420.03 ms |
| Writer elapsed time, on | 416.21 ms | 553.56 ms |

Each enabled trial recorded one interrupt wake, zero or one package-idle wakes, and zero bytes charged to the watcher by the process disk-write counter. Directory metadata changes still involve filesystem work. The counters are process-specific and exclude work done by macOS services. They do not count system resumes from sleep. Writer times were noisy and overlapped across conditions, with mixed controls ranging from 399.85 to 768.00 ms. Three trials cannot establish a reliable throughput penalty.

[Raw trial results](trials.jsonl) come from `make benchmark`. The C helper takes two snapshots using `proc_pid_rusage` and converts Mach CPU ticks to milliseconds. The footprint is an end reading. The other process metrics are deltas.

## Installed agent

The installed background agent watched the home directory during [a 90.01-second observation](installed.jsonl) with normal workspace activity and no deliberate cleanup workload in that tree. It used 1.016 ms of CPU time (about 0.0011% of one core), ended at 1.657 MiB of physical footprint, and recorded zero interrupt wakes, package-idle wakes and attributed write bytes. It held no power assertion when checked. This short awake sample cannot establish overnight drain. Reproduce with `make .build/measure` and `python3 Benchmarks/run.py PID 90` using the PID from `./no_store status`.

## Battery and sleep test on a physical Mac

The snapshot helper reads the Mac's raw battery charge counter and login-agent status. It does not run during the measurement interval. It will exit without an estimate on unsupported hardware or external power. The arithmetic and missing-sensor path were tested here. Hardware readings remain unverified.

1. Install the agent. Disconnect power for each entire trial. Keep brightness, power mode, network, applications, workload, and starting charge comparable. Avoid external displays that supply power.
2. Check `./no_store status` for an enabled trial. Use `./no_store stop` for a disabled one and `./no_store start` to resume. Do not restart or change agent state during a trial.
3. Take the first snapshot, wait for the trial, then run the second command. The first command overwrites the previous starting snapshot.

```sh
python3 Benchmarks/battery.py > .build/before.json
python3 Benchmarks/battery.py .build/before.json
```

4. Compare matched awake sessions of at least an hour. Separately, compare full nights of ordinary lid-closed sleep, taking snapshots immediately before and after. Check `pmset -g log` for unrelated wakes or charging. Discard interrupted trials.
5. Repeat in alternating order. Compare the median whole-machine percentage points per hour with the agent enabled and disabled. Report the spread and treat differences smaller than normal variation as inconclusive. Restore the running agent after the last disabled trial.

## Native directory exclusions

Run `make build .build/measure` followed by `python3 Benchmarks/exclusions.py` from the checkout. Two concurrent watchers observe the same temporary root, one with its build subdirectory excluded. Each batch writes 3,000 one-byte object files and allows three seconds for event delivery.

| Batch | Control CPU (ms) | Excluded CPU (ms) |
|---|---:|---:|
| 1 | 9.331 | 0.094 |
| 2 | 7.827 | 0.000 |
| 3 | 8.437 | 0.000 |

These are process CPU deltas on the same virtual Mac. A zero indicates no measured CPU increase. This test covers a directory in the native filter list. Rules beyond the native limit still protect files but may have different CPU costs.
