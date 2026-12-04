"""Read the default Exchange calendar using the Mac's existing Kerberos session."""

from datetime import datetime, timedelta, timezone
from math import ceil
import os
import subprocess
from xml.etree import ElementTree as ET

NS = {"soap": "http://schemas.xmlsoap.org/soap/envelope/",
      "m": "http://schemas.microsoft.com/exchange/services/2006/messages",
      "t": "http://schemas.microsoft.com/exchange/services/2006/types"}
FIELDS = ("item:Subject", "calendar:Start", "calendar:End", "calendar:IsAllDayEvent",
          "calendar:IsCancelled", "calendar:MyResponseType", "calendar:IsMeeting")
RUSSIAN = "АБВГДЕЁЖЗИЙКЛМНОПРСТУФХЦЧШЩЪЫЬЭЮЯ"
ENCODE = dict(zip(RUSSIAN, "abcdefghijklmnopqrstuvwxyz!#$%&*="))
ALLOWED = set(" ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789:-+.,/()?")


def title_lines(title):
    words = "".join(ENCODE.get(c, c if c in ALLOWED else " ") for c in title.upper()).split()
    lines = []
    for word in words:
        if lines and len(lines[-1]) + len(word) + 1 <= 20:
            lines[-1] += " " + word
        else:
            lines.append(word if len(word) <= 20 else word[:17] + "...")
    if len(lines) > 3:
        lines = lines[:3]
        lines[-1] = lines[-1][:17].rstrip() + "..."
    return (lines + [""] * 3)[:3]


def read_calendar(start, end):
    properties = "".join(f'<t:FieldURI FieldURI="{field}"/>' for field in FIELDS)
    start = start.astimezone(timezone.utc).isoformat()
    end = end.astimezone(timezone.utc).isoformat()
    request = f"""<soap:Envelope xmlns:soap="{NS['soap']}" xmlns:m="{NS['m']}" xmlns:t="{NS['t']}">
    <soap:Header><t:RequestServerVersion Version="Exchange2016"/></soap:Header>
    <soap:Body><m:FindItem Traversal="Shallow">
    <m:ItemShape><t:BaseShape>IdOnly</t:BaseShape>
      <t:AdditionalProperties>{properties}</t:AdditionalProperties></m:ItemShape>
    <m:CalendarView StartDate="{start}" EndDate="{end}" MaxEntriesReturned="400"/>
    <m:ParentFolderIds><t:DistinguishedFolderId Id="calendar"/></m:ParentFolderIds>
    </m:FindItem></soap:Body></soap:Envelope>"""
    received = subprocess.run(
        ["/usr/bin/curl", "-fsS", "--negotiate", "-u", ":", "--max-time", "20",
         "-H", "Content-Type: text/xml; charset=utf-8",
         "-H", f"SOAPAction: {NS['m']}/FindItem",
         "--data-binary", "@-", os.environ["GEEKMAGIC_EWS_URL"]],
        input=request.encode(), stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True,
    )
    try:
        xml = ET.fromstring(received.stdout)
    except ET.ParseError as error:
        raise ValueError("Invalid Exchange calendar response") from error
    root = xml.find(".//m:RootFolder", NS)
    if (xml.findtext(".//m:ResponseCode", namespaces=NS) != "NoError"
            or root is None or root.get("IncludesLastItemInRange") != "true"):
        raise ValueError("Exchange calendar response unavailable or incomplete")
    rows = []
    for item in root.findall("./t:Items/t:CalendarItem", NS):
        fields = {child.tag.split("}")[-1]: child.text for child in item}
        if (fields.get("IsCancelled") == "true" or fields.get("IsAllDayEvent") == "true"
                or fields.get("MyResponseType") == "Decline" or fields.get("IsMeeting") != "true"):
            continue
        start = datetime.fromisoformat(fields["Start"].replace("Z", "+00:00"))
        end = datetime.fromisoformat(fields["End"].replace("Z", "+00:00"))
        if end > start:
            rows.append((start, end, fields.get("Subject") or "Встреча"))
    return sorted(rows)


def calendar_display(rows, now):
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    today = [r for r in rows if midnight <= r[0] < midnight + timedelta(days=1)]
    upcoming = next((r for r in rows if r[0] >= now), None)
    total = str(len(today))
    left = str(sum(r[0] >= now for r in today))
    if upcoming is None:
        return dict(when="", timer="--:--", l1="", l2="", l3="", total=total, left=left,
                    note=title_lines("Встреч нет")[0])
    start, _, title = upcoming
    minutes = ceil((start - now).total_seconds() / 60)
    hours, remainder = divmod(minutes, 60)
    timer = f"{hours:02}:{remainder:02}" if hours < 100 else f"{hours // 24}d{hours % 24}h"
    local = start.astimezone(now.tzinfo)
    weekday = ("ПН", "ВТ", "СР", "ЧТ", "ПТ", "СБ", "ВС")[local.weekday()]
    day = "СЕГОДНЯ" if now.date() == local.date() else weekday
    return dict(when=title_lines(f"{day} {local:%H:%M}")[0], timer=timer,
                **dict(zip(("l1","l2","l3"), title_lines(title))), total=total, left=left, note="")
