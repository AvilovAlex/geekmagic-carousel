"""Local data bridge for the GeekMagic carousel."""

import argparse
from datetime import datetime, timedelta
from math import ceil
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
import subprocess
import sys
from threading import Thread
import time
from urllib.request import urlopen

from calendar_source import calendar_display, read_calendar, title_lines
from token_tv.sources import SourceError, codex_payload, logged_in_email
from token_tv.usage import five_hour, long_window, normalize_codex, window_minutes

import diary


def weather():
    with urlopen(os.environ["GEEKMAGIC_WEATHER_URL"], timeout=8) as response:
        reading = json.load(response)["current"]
    conditions = {
        0: "Ясно", 1: "Малооблачно", 2: "Облачно", 3: "Пасмурно",
        45: "Туман", 48: "Туман",
        51: "Морось", 53: "Морось", 55: "Морось", 56: "Морось", 57: "Морось",
        61: "Дождь", 63: "Дождь", 65: "Сильный дождь", 66: "Дождь", 67: "Дождь",
        71: "Снег", 73: "Снег", 75: "Снег", 77: "Снежные зёрна",
        80: "Ливень", 81: "Ливень", 82: "Ливень", 85: "Снегопад", 86: "Снегопад",
        95: "Гроза", 96: "Гроза с градом", 99: "Гроза с градом",
    }
    code = reading["weather_code"]
    condition = " ".join(line for line in title_lines(conditions.get(code, "")) if line)
    return dict(temp=f'{reading["temperature_2m"]:+.0f} C',
                feels=f'{reading["apparent_temperature"]:+.0f} C', condition=condition)


def codex_usage():
    home = os.environ.get("CODEX_HOME", "~/.codex")
    email = logged_in_email("codex", home)
    if not email:
        raise ValueError("Codex session unavailable")
    windows = normalize_codex(codex_payload({"email": email, "source_home": home}))
    short, week = five_hour(windows), long_window(windows)
    if not week or window_minutes(week) != 10080:
        raise ValueError("Codex weekly limit unavailable")

    def minutes_until_reset(window):
        reset_time = window["resets_at"]
        if reset_time is None:
            raise ValueError("Codex reset time unavailable")
        return max(0, ceil((reset_time - time.time()) / 60))

    def reset(minutes):
        hours, minute = divmod(minutes, 60)
        return f"{hours // 24}d {hours % 24}h" if hours >= 24 else f"{hours:02}:{minute:02}"

    return dict(short="--" if short is None else f'{100-short["used_percent"]:.0f}%',
                week=f'{100-week["used_percent"]:.0f}%',
                short_reset="" if short is None else reset(minutes_until_reset(short)),
                week_reset=reset(minutes_until_reset(week)))


def aff_display(reading):
    return {
        "sprint": reading["sprint"],
        "period": reading["period"],
        "completion": reading["completion"],
        "progress": reading["progress"],
        "top": f'{reading["to_do"]!s:<12}{reading["in_progress"]}',
        "bottom": f'{reading["review"]!s:<12}{reading["testing"]}',
    }


def serve(bind, device):
    def aff():
        with urlopen(os.environ["GEEKMAGIC_AFF_URL"], timeout=5) as response:
            return aff_display(json.load(response))

    def calendar():
        midnight = datetime.now(diary.TIMEZONE).replace(hour=0, minute=0, second=0, microsecond=0)
        return read_calendar(midnight, midnight + timedelta(days=8))

    cache = {}
    fallbacks = {
        "/calendar": dict(when="", timer="--:--", l1=title_lines("НЕТ СВЯЗИ")[0],
                          l2="", l3="", total="--", left="--"),
        "/usage": dict(short="--", week="--", short_reset="", week_reset=""),
        "/weather": dict(temp="--", feels="--", condition=title_lines("НЕТ ДАННЫХ")[0]),
        "/aff": aff_display(dict(sprint="AFF", period="--", completion="-- / --", progress=0,
                                 to_do="--", in_progress="--", review="--", testing="--")),
    }
    settings = {
        "/calendar": (120, 600, calendar),
        "/usage": (60, 300, codex_usage),
        "/weather": (900, 2700, weather),
        "/aff": (45, 120, aff),
    }

    def refresh(path, interval, loader):
        while True:
            try:
                cache[path] = (time.monotonic(), loader())
            except (OSError, ValueError, KeyError, RuntimeError, ImportError, SourceError,
                    subprocess.SubprocessError) as error:
                print(f"{path}: {type(error).__name__}", file=sys.stderr)
            time.sleep(interval)

    def data(path):
        if path == "/clockdata":
            return {**data("/weather"), **data("/usage")}
        if path == "/diary":
            reading = diary.read_current()
            states = ("НЕТ ДАННЫХ О СНЕ", "БОДРСТВУЕТ", "СПИТ")
            reading["status"] = title_lines(states[reading["state"]])[0]
            return reading
        fetched, reading = cache.get(path, (0, None))
        if reading is None or time.monotonic() - fetched > settings[path][1]:
            return fallbacks[path]
        if path == "/calendar":
            display = calendar_display(reading, datetime.now(diary.TIMEZONE))
            note = display.pop("note")
            display["l1"] = display["l1"] or note
            return display
        return reading

    seen = set()
    limits_seen = None

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            nonlocal limits_seen
            if self.client_address[0] not in {bind, device}:
                self.send_error(403)
                return
            if self.path not in {*settings, "/diary", "/clockdata"}:
                self.send_error(404)
                return
            try:
                reading = data(self.path)
                content = json.dumps(reading, separators=(",", ":")).encode("ascii")
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(content)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(content)
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                self.send_error(503)
                return
            if self.client_address[0] == device and self.path not in seen:
                seen.add(self.path)
                print(f"GeekMagic fetched {self.path}", flush=True)
            if self.client_address[0] == device and self.path == "/clockdata":
                limits = (reading["short"], reading["week"])
                if limits != limits_seen:
                    limits_seen = limits
                    print(f"GeekMagic Codex balance: 5h={limits[0]}, 7d={limits[1]}", flush=True)

        def log_message(self, format, *args):
            pass

    with ThreadingHTTPServer((bind, 8796), Handler) as server:
        for path, (interval, _, loader) in settings.items():
            Thread(target=refresh, args=(path, interval, loader), daemon=True).start()
        server.serve_forever()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mac_ip")
    parser.add_argument("geekmagic_ip")
    args = parser.parse_args()
    serve(args.mac_ip, args.geekmagic_ip)
