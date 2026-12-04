#!/usr/bin/env python3
from datetime import datetime
import json
import os
from pathlib import Path
import subprocess
from zoneinfo import ZoneInfo

DIRECTORY = Path(__file__).resolve().parent
APP_DATA = Path.home() / "Library/Containers/com.neumandev.mybaby/Data"
TIMEZONE = ZoneInfo(os.environ.get("GEEKMAGIC_TZ", "Europe/Moscow"))


def read_diary():
    profile = os.environ["GEEKMAGIC_DIARY_PROFILE"]
    reader = Path(os.environ.get("GEEKMAGIC_DIARY_READER", DIRECTORY / "build/baby-diary-reader"))
    shared = APP_DATA / "Library/Stores/DefaultRealmSwiftSharedStackProvider"
    for paths in (sorted(shared.glob("*/DefaultRealmProviderTargetFileName")),
                  [APP_DATA / "Documents/default.realm"]):
        matches = []
        for path in paths:
            if path.is_file():
                output = subprocess.check_output(
                    [str(reader), str(path), profile],
                    timeout=5, stderr=subprocess.DEVNULL,
                )
                diary = json.loads(output)
                if diary is not None:
                    matches.append(diary)
        if len(matches) == 1:
            return matches[0]
        if matches:
            raise ValueError("More than one matching diary")
    raise ValueError("Diary profile not available")


def duration(milliseconds):
    hours, minutes = divmod(milliseconds // 60_000, 60)
    return f"{hours:02}:{minutes:02}" if hours < 100 else ">99h"


def metrics(diary, now):
    current = int(now.timestamp() * 1000)
    completed = [(start, end, night) for start, end, night in diary["sleep"]
                 if start is not None and end is not None and start < end <= current]
    running = [(start, night) for start, end, night in diary["sleep"]
               if start is not None and end is None and start <= current]
    last = max(completed, key=lambda sleep: sleep[1], default=None)
    active = max(running, default=None)
    if active is not None and (last is None or active[0] >= last[1]):
        start, night = active
        state, elapsed = 2, duration(current - start)
        completed.append((start, current, night))
    elif last is not None:
        state, elapsed = 1, duration(current - last[1])
    else:
        state, elapsed = 0, "--:--"

    night_start = max((start for start, _, night in completed if night), default=None)
    total = "--:--"
    if night_start is not None:
        asleep, through = 0, night_start
        for start, end, _ in sorted(completed):
            # Merge overlaps so duplicate sleep records cannot inflate the total.
            if end > through:
                asleep += end - max(through, start)
                through = end
        total = duration(asleep)
    last_feed = max((stamp for stamp in diary["feeding"] if stamp is not None and stamp <= current),
                    default=None)
    return {
        "state": state,
        "timer": elapsed,
        "today": total,
        "last": duration(last[1] - last[0]) if last else "--:--",
        "feeding": duration(current - last_feed) if last_feed is not None else "--:--",
        "updated": now.strftime("%H:%M"),
    }


def read_current():
    diary = read_diary()
    return metrics(diary, datetime.now(TIMEZONE))
