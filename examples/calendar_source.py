#!/usr/bin/env python3
"""Send the events of an .ics file to helloOnce as a source. Run it as often as you like: nothing is written twice.

    ~/.local/bin/helloonce register-source --name "My calendar" --kind calendar > my-calendar.json    # once
    python3 calendar_source.py demo.ics --source my-calendar.json

my-calendar.json holds the address to write to and a token that can only write there. Keep it private.
Python 3.9+, standard library only. A repeating event is sent once, with its rule; it is not expanded.
"""
import argparse
from datetime import datetime, timezone
import hashlib
import json
import re
import sys
import urllib.error
import urllib.request
from zoneinfo import ZoneInfo

direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))   # this computer only, never a proxy


def read_events(text):
    """Each VEVENT as {NAME: (parameters, value)}. Parts nested in it, such as alarms, are skipped."""
    event, nested = None, 0
    for line in re.sub(r"\r?\n[ \t]", "", text).splitlines():            # long lines are folded; join them
        head, _, value = line.partition(":")
        name, *parameters = head.upper().split(";")
        if line == "BEGIN:VEVENT":
            event, nested = {}, 0
        elif line == "END:VEVENT":
            yield event
            event = None
        elif event is not None and name in ("BEGIN", "END"):
            nested += 1 if name == "BEGIN" else -1
        elif event is not None and not nested:
            zone = re.search(r'TZID="?([^";:]+)', head)
            event[name] = (zone.group(1) if zone else None, re.sub(r"\\(.)", lambda m: "\n" if m[1] in "nN" else m[1], value))


def moment(event, name):
    """(time with a timezone, whether it is a whole day). Times without a zone are this computer's local time."""
    zone, value = event[name]
    if len(value) == 8:
        return datetime.strptime(value, "%Y%m%d").astimezone(), True
    time = datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    if value.endswith("Z"):
        return time.replace(tzinfo=timezone.utc), False
    return (time.replace(tzinfo=ZoneInfo(zone)) if zone else time.astimezone()), False


def as_event(event):
    """What helloOnce receives. The text says the full date, time and zone: that is what an agent reads later."""
    start, whole_day = moment(event, "DTSTART")
    text = event.get("SUMMARY", (None, "Untitled event"))[1] + ". " + start.strftime("%A %Y-%m-%d")
    if whole_day:
        text += ", all day"
    else:
        text += start.strftime(", %H:%M")
        if "DTEND" in event:
            end = moment(event, "DTEND")[0].astimezone(start.tzinfo)
            text += end.strftime(" to %H:%M" if end.date() == start.date() else " to %Y-%m-%d %H:%M")
        text += start.strftime(" (UTC%z)")
    for name, label in (("LOCATION", "Place"), ("RRULE", "Repeats"), ("STATUS", "Status"), ("DESCRIPTION", "Notes")):
        if event.get(name, (None, ""))[1]:
            text += f"\n{label}: {event[name][1]}"
    body = {"occurred_at": start.isoformat(), "text": text[:12000], "attributes": {"uid": event["UID"][1]}}
    # The same content gives the same id, so a second run is a no-op. Changed content gives a new id.
    body["event_id"] = "ics:" + hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()[:40]
    return body


def main():
    parser = argparse.ArgumentParser(description="Send the events of an .ics file to helloOnce.")
    parser.add_argument("ics")
    parser.add_argument("--source", default="my-calendar.json", help="what register-source printed (default: %(default)s)")
    args = parser.parse_args()
    with open(args.source, encoding="utf-8") as file:
        saved = json.load(file)
    with open(args.ics, encoding="utf-8-sig", newline="") as file:
        events = [as_event(event) for event in read_events(file.read())]
    new = 0
    for event in events:
        request = urllib.request.Request(saved["events_url"], json.dumps(event).encode(), {
            "Authorization": "Bearer " + saved["write_token"], "Content-Type": "application/json"})
        try:
            with direct.open(request, timeout=30) as response:
                new += response.status == 202                            # 202: new. 200: it already has this one.
        except urllib.error.HTTPError as error:
            sys.exit(f"helloOnce refused {event['event_id']} ({error.code}): {error.read().decode()}")
        except urllib.error.URLError as error:
            sys.exit(f"helloOnce is not answering ({error.reason}). Open the app and run this again.")
    print(f"{len(events)} events read, {new} new, {len(events) - new} already there")


if __name__ == "__main__":
    main()
