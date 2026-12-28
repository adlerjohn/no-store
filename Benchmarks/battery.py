"""Take manual, read-only, whole-machine battery snapshots, even across sleep."""
import argparse
import json
import os
import plistlib
import subprocess
import time
from pathlib import Path


def snapshot():
    raw = subprocess.check_output(
        ["ioreg", "-a", "-r", "-c", "AppleSmartBattery"])
    rows = plistlib.loads(raw) if raw.strip() else []
    if not rows:
        raise SystemExit("No AppleSmartBattery sensor. No battery estimate is available.")
    row = rows[0]
    if row.get("ExternalConnected", True) or row.get("IsCharging", False):
        raise SystemExit("Disconnect external power before sampling.")
    capacity = row.get("AppleRawCurrentCapacity")
    maximum = row.get("AppleRawMaxCapacity")
    if capacity is None or not maximum:
        raise SystemExit("Raw charge counters unavailable. Refusing to estimate.")
    result = subprocess.run(
        ["launchctl", "print", f"gui/{os.getuid()}/com.github.adlerjohn.no-store"],
        stdout=subprocess.PIPE, text=True, stderr=subprocess.DEVNULL)
    if result.returncode == 0 and "state = running" not in result.stdout:
        raise SystemExit("Agent loaded but not running. Check ./no_store status.")
    return dict(time=time.time(), charge=capacity, full=maximum,
                agent=result.returncode == 0)


def rate(a, b):
    if a["agent"] != b["agent"]:
        raise ValueError("Agent state changed during trial.")
    hours = (b["time"] - a["time"]) / 3600
    if hours <= 0 or b["charge"] > a["charge"]:
        raise ValueError("Check timestamps and charging during trial.")
    return dict(agent=a["agent"], hours=round(hours, 3),
                percentage_points_per_hour=round(
                    100 * (a["charge"] - b["charge"]) / a["full"] / hours, 4))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("before", nargs="?", type=Path,
                        help="JSON snapshot to compare against")
    args = parser.parse_args()
    current = snapshot()
    if args.before:
        current = rate(json.loads(args.before.read_text()), current)
    print(json.dumps(current))
