# Bring your own data

[简体中文](sources.zh-CN.md) · [Get started](README.md) · [Tool reference](tools.md)

There are four ways in. Pick the first one that fits.

| Your data | Use | You write |
| --- | --- | --- |
| Text files in a folder | [A folder](#text-files-connect-the-folder) | Nothing |
| Things that happen: a booking, a grade, a delivery | [Events](#events) | A small program |
| Readings all day long: temperature, progress, on or off | [The status board](#the-status-board) | A small program |
| Readings, and helloOnce should run the program for you | [A plugin](#plugins) | A small program and a manifest |

helloOnce never calls your program for data. Your program reads your data and sends it, on the same Mac.

## Text files: connect the folder

In the app: **Connectors › Sources › Add › Folder**. helloOnce reads `.md`, `.markdown` and `.txt` files and checks for changes every minute. When you edit a file, the new version replaces the old one in search.

This is also the easiest choice when your data changes a lot. Have your program rewrite a text file.

## Events

[`calendar_source.py`](../../examples/calendar_source.py) is a complete example in under 100 lines.

### 1. Register the source

```bash
umask 077
~/.local/bin/helloonce register-source --name "My calendar" --kind calendar \
  --description "Events from an .ics file" > my-calendar.json
```

macOS asks you to confirm. In 0.2.0 that dialog is in Chinese: **允许** is Allow, **拒绝** is Deny. The file then holds:

```json
{
  "id": "cf67c8…",
  "name": "My calendar",
  "kind": "calendar",
  "write_token": "fms_…",
  "events_url": "http://127.0.0.1:8765/api/sources/cf67c8…/events",
  "status_url": "http://127.0.0.1:8765/api/sources/cf67c8…/status"
}
```

Have your program read this file when it runs. Do not copy the token anywhere else.

The token is printed only once. If a source with that name is in use, the command is refused with exit code 1, and `>` has already emptied the file. So run it once, and use a different file for each source.

`kind` decides the category your events belong to. Agents see it as `category` in every result:

| `kind` | `category` |
| --- | --- |
| `calendar` | `calendar` |
| `email` | `email` |
| `chat` | `chat` |
| `health` | `health` |
| `location` | `location` |
| `files` | `document` |
| `browsing` | `browsing` |
| Anything else, `smart_home` and `finance` included | `other` |

You can choose your own word: 2 to 32 lowercase letters, digits, `_` or `-`, starting with a letter.

### 2. Send an event

The commands on the rest of this page read the address and the token from that file:

```bash
EVENTS_URL=$(python3 -c 'import json; print(json.load(open("my-calendar.json"))["events_url"])')
STATUS_URL=$(python3 -c 'import json; print(json.load(open("my-calendar.json"))["status_url"])')
TOKEN=$(python3 -c 'import json; print(json.load(open("my-calendar.json"))["write_token"])')

curl "$EVENTS_URL" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "event_id": "book-club-2027-01-08",
    "occurred_at": "2027-01-08T19:00:00+08:00",
    "text": "Book club on Friday 2027-01-08, 7:00 pm to 9:00 pm (UTC+08:00), at Harbor Library.",
    "attributes": {"uid": "book-club"}
  }'
```

```json
{"source_id":"cf67c8…","event_id":"book-club-2027-01-08","job_id":"5a0b1f…","status":"queued","deduplicated":false}
```

A few seconds later an agent can find it.

| Field | |
| --- | --- |
| `event_id` | Your id for this event, the same on every retry. 1 to 160 letters, digits, `.`, `_`, `:` or `-`, starting with a letter or digit. |
| `occurred_at` | When it happens or happened, with a time zone (`Z` or `+08:00`). |
| `text` | What an agent will read. 1 to 12,000 characters. |
| `attributes` | Optional JSON, up to 16 KB. Kept with the original. **It cannot be searched.** |

Three things make the difference between data that is there and data that gets found:

- **Put everything that matters in `text`**, including the full date, the time and the time zone. Search results show only the day, in the owner's time zone, so an evening event elsewhere can appear under another date.
- **Write facts, not conclusions.** "Weight 70 kg", not "Weight is improving".
- **One event for one thing worth remembering.** Not one per minute.

### 3. Handle the answer

| Status | Meaning | Do |
| --- | --- | --- |
| `202` | New, accepted | Go on |
| `200` | The same event was sent before | Go on. Nothing is written twice. |
| `400` | A field is wrong. `detail` says which. | Fix it |
| `401` | Wrong token, or the owner disconnected the source | Stop. Do not retry. |
| `403` | Sent from a web page on another site, or with a plugin's token | Send it from a program |
| `409` | This `event_id` exists with different content | Use a new id |
| `413` | Larger than 64 KB | Split it |

If helloOnce is not running, the connection fails. Send the same events again later.

**Running it again.** `calendar_source.py` makes `event_id` from the content. The same event gives the same id, so you can send the whole file every time.

**Changes.** An event you sent cannot be edited or withdrawn. If a meeting moves, the example sends it as a new event and the old one stays, so an agent finds both. If your data changes often, [connect a folder](#text-files-connect-the-folder) instead.

## The status board

For a device that reports all day. Readings go to a board that shows the current value. No model reads them. Every six hours helloOnce writes down what changed.

It uses the same source and the same token, at `status_url`.

Say once what you report:

```bash
curl -X PUT "$STATUS_URL/series" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"series": [
    {"series": "device.printer.state", "kind": "state", "interval": 60,
     "label": "Printer", "states": ["idle", "printing", "error"]},
    {"series": "home.living.temperature", "kind": "number", "interval": 300,
     "label": "Living room", "unit": "°C", "change": {"step": 1.5, "levels": [28]}}
  ]}'
```

```json
{"series":2}
```

Then send readings:

```bash
NOW=$(date -u +%Y-%m-%dT%H:%M:%SZ)
curl "$STATUS_URL/readings" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d "{\"readings\": [
    {\"series\": \"device.printer.state\", \"ts\": \"$NOW\", \"value\": \"printing\"},
    {\"series\": \"home.living.temperature\", \"ts\": \"$NOW\", \"value\": 21.5}
  ]}"
```

```json
{"stored":2,"changes":0}
```

An agent reads them with `data_get`, one group at a time. **Read Your Data** has to be on for it:

```text
data_get(user_id="me", key="status:now:home")

Status right now (2026-12-29 13:59), home:
Living room: 21.5 °C (just now)
```

| Field of a series | |
| --- | --- |
| `series` | Two to five lowercase parts joined by dots. The first part picks the group: `device.…` or `home.…`. |
| `kind` | `number`, `state` (one lowercase word) or `progress` (0 to 100). |
| `interval` | How often you normally report, in seconds. An older value is marked as possibly out of date. |
| `label`, `unit` | What people see. |
| `states` | The words a `state` may use. |
| `change` | What counts as a change. Numbers: `step` (moved this far) or `levels` (crossed one). Progress: `marks`. |
| `track` | `"body"` for body data such as weight. It then appears under `status:now:body`. |
| `retention` | `keep`, `latest` or `days:N`. By default body data is kept, progress keeps the latest value, the rest ten days. |

- `PUT …/series` replaces the whole list. Always send all your series.
- Sending the same reading again changes nothing.
- If one reading is wrong, none of that request is stored. The reply is `400` with a `code`: `undeclared_series`, `invalid_time`, `invalid_value` and so on.

## Plugins

A plugin is a folder with a manifest and a program. helloOnce starts the program, gives it a token and restarts it if it stops. In 0.2.0 plugins send readings, not events.

Four come with helloOnce: `home-assistant`, `mqtt`, `bambu-lab` and `webhook`. See what they need:

```bash
~/.local/bin/helloonce plugin list
```

Make your own from a template:

```bash
~/.local/bin/helloonce plugin new ~/my-device
```

You get two files. `helloonce-plugin.json` says what the plugin is, what it asks the user for (`needs`) and when to run (`run`). `read.py` reads the device once and sends the result:

```python
from helloonce_plugin import declare, need, reading, send

declare([{"series": "device.my_device.power", "kind": "state", "interval": 60, "label": "My device"}])
send([reading("device.my_device.power", "on")])
```

The template expects a device that answers `GET /status` with JSON such as `{"power": true, "temperature": 23.4}`. No device at hand? Pretend, in a second terminal:

```bash
mkdir -p ~/fake-device && cd ~/fake-device
echo '{"power": true, "temperature": 23.4}' > status
python3 -m http.server 8080 --bind 127.0.0.1
```

Try the plugin. This stores nothing:

```bash
~/.local/bin/helloonce plugin check ~/my-device --set url=http://127.0.0.1:8080
```

Look for `"ok": true`, and for the values under `now`. If it fails, `ran.log` has what your program printed. Then install it, see how it is doing, and remove it:

```bash
~/.local/bin/helloonce plugin install ~/my-device --set url=http://127.0.0.1:8080
~/.local/bin/helloonce plugin status my-device
~/.local/bin/helloonce plugin remove my-device
```

| `run` in the manifest | |
| --- | --- |
| `{"when": "every", "every": 30, "timeout": 20, "argv": ["{python}", "read.py"]}` | Started every 30 seconds. Reads once and ends. |
| `{"when": "always", "argv": ["{python}", "read.py"]}` | Keeps running. Restarted if it stops. |

A need of type `secret` goes into the macOS Keychain. Pass it as an environment variable so it stays out of the command: a need called `token` is read from `HELLOONCE_NEED_TOKEN`.

Only install plugins you trust. A plugin is a program that runs as you.

## Tokens and permissions

There are two kinds of token. Keep them apart.

| Token | Can | Cannot |
| --- | --- | --- |
| Source token `fms_…` | Send events and readings to one source | Read anything, change settings, use MCP |
| Connection token `fma_…` | Use the MCP tools, once the owner turns on **Read Your Data** | Use the `/api/…` addresses, see original files or passwords |

- One source for each program and one connection for each agent, so you can stop one without the others.
- Keep tokens in a file only you can read (`chmod 600`) or in the Keychain. Not in code, addresses, logs or chats.
- helloOnce listens on `127.0.0.1` only. Do not open port 8765 to a network. For data from another machine, run the sending program on this Mac and let it fetch from there.

**A token leaked?** Disconnect that source or agent in the app. The old token stops working at once. Then register it again under the same name to get a new one. A source registered again starts over: what it wrote before stays, so send only what is new, or agents will find things twice.

**To stop a source**, disconnect it in the app under **Connectors › Sources › Customize**. Its token stops working. Records it already wrote stay. **To stop an agent**, turn off **Read Your Data**, or disconnect it, under **Connectors › Agents**. It cannot unsee what it already read.
