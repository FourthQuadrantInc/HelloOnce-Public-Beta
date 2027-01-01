# MCP tool reference

[简体中文](tools.zh-CN.md) · [Get started](README.md) · [Bring your own data](sources.md)

helloOnce 0.3.4 offers 17 tools on one MCP server, `my-data-wallet`. Call `tools/list` for the exact schemas. This page says what each tool is for and what to look at in the reply.

## What applies to every tool

**`user_id`** is `"me"`. **`backend`**, where a tool requires it, is `"local"`.

**Access.** Your token identifies your connection. The owner decides what it may do, and can change that at any time. `data_health` tells you where you stand:

| `access` in `data_health` | What works |
| --- | --- |
| `ask` | Nothing can be read yet. `data_search` answers `withheld`. An agent you register yourself starts here. |
| not there | Full access: every tool on this page. |
| `full` | `data_search`, `data_get`, `data_open`, `data_catalog` and `data_changes`. The owner set **How Deep It Can Read** below **Originals**, so exact words are left out and writing back is refused. |
| `selected` | `data_search`, `data_get`, `data_open`, `data_catalog` and `data_changes`, only for the kinds of data the owner chose earlier. |
| `stopped` | Only `data_health`. The owner turned reading off. |
| `reconnect` | Only `data_health`. No valid token came with this stdio connection. |

The owner switches between `ask` or `stopped` and full access with **Read Your Data**, in the app under **Connectors › Agents**. A new session is not needed.

**Refusals** come back as a tool result with `isError: true` and a sentence. A token that was removed gets HTTP `401`. Do not retry a refusal in a loop. The most common one is:

```text
Information access is limited. The wallet owner can review it in the ledger.
```

**Some things never come out**, even with full access: passwords and other credentials. Original files come only through `data_original`, one at a time, for something the agent has already read.

**Sentences are for people.** `usage`, `why`, `source` and `note` are in the owner's language, Chinese or English. Branch on `status`, `key` and `category`, never on a sentence.

## Reading

### `data_search`

Answers a table of questions with facts and their sources.

| Parameter | |
| --- | --- |
| `questions` | A list of rows. Each needs `id`, `need`, `reason` and `use`. |
| `question` | Instead of `questions`: one question as a string. Refused while access is `ask`. |
| `budget_tokens` | Size limit for the reply. Default 8,000 per row, at most 32,000 in total. |
| `force` | `true` sends again what this session already received. |
| `top_k` | How many results per row. Default 40; `budget_tokens` usually ends it sooner. |
| `exclude_source_agents` | `["self"]` leaves out what your own agent wrote. `["codex"]` leaves out one kind of agent. |

A row can also have:

| Field | |
| --- | --- |
| `time_range` | `{"since": "2027-01-01", "until": "2027-01-31"}`. A bare date in `until` includes that day. |
| `subject` | The name of the person it is about. Leave it out for the owner. |
| `want` | `"list"` to go through every match, page by page. Also `"overview"`, `"fact"`, `"count"`. |
| `facts_only` | `true` leaves out helloOnce's own inferences. |
| `cursor` | The next page of a list, from the previous reply. |

Read these in the reply:

| Field | |
| --- | --- |
| `questions[].id`, `.status` | One entry per row: `answered`, `already_delivered`, `not_found` or `withheld`. |
| `questions[].results[]` | The facts. `text` is the content. |
| `questions[].inferred[]` | Guesses, when there are any. Present them as guesses. |
| `results[].metadata.key` | Pass it to `data_get`. |
| `.when` | Its day in the owner's time zone. The time of day is only in `text`. |
| `.source` | Where it came from, in words. With `selected` access you get `.category` instead: what kind of data it is. |
| `.status` | `candidate_unreviewed`: nobody has confirmed it. Not with `selected` access. |
| `.source_nature` | How helloOnce knows, when that isn't the usual way: the user's own words, derived from records, and so on. |
| `.quotes` | The original words it rests on, when they aren't in `text` already. |

Since 0.3.0 a search reply leaves out what only helloOnce itself uses, such as `framework_id`, `fingerprint`, `provenance` and `source_name`, so more of it is content. `data_get` with the `key` gives all of one item.

The same text can appear twice, once as a passage (`chk:…`) and once as a record (`rec:…`). Compare the text to drop the copy, as `ask.py` does.

**Refused when** `questions` and `question` are both missing, or a row lacks one of its four fields. While access is `ask`, also when you send more than one row or use an optional field.

While access is `ask`, the answer is `withheld` with the reason `needs_approval`. Tell the user to turn on **Read Your Data**, then ask again.

With `selected` access, a question outside the chosen kinds answers `not_found`. You cannot tell it apart from missing data.

### `data_get`

Reads one item by its key.

| Parameter | |
| --- | --- |
| `key` | From a search result, the catalog or a change. |
| `budget_tokens` | Size limit for the reply. |

| Key | What it is |
| --- | --- |
| `rec:…` | A record |
| `chk:…` | A passage of a text |
| `scene:health`, `scene:health/visits` | A part of the catalog |
| `status:now:device`, `status:now:home`, `status:now:body` | Current readings from devices |

Look at `result.text` and `result.metadata`, the same as in a search result. `result: null` means there is no such item or you may not read it. The reply does not say which.

Ask for one status group at a time. Plain `status:now` returns only one group.

### `data_open`

Shows the owner a photo, or plays a recording, in helloOnce on their Mac. Use it only when they ask to see or hear something. No file comes back to you.

| Parameter | |
| --- | --- |
| `key` | A `rec:…` or `chk:…` key you have already been given. |
| `start_seconds`, `end_seconds` | For recordings: the part to play. Leave both out to play the passage a `chk:…` key points to, or the whole recording for a `rec:…` key. |

`status` is `requested` when it has been passed to the app, `viewer_unavailable` when there is no Mac app to show it, and `unavailable` when it can't be shown.

### `data_original`

Hands over the original file behind a record you have read. Use it only when the task needs the file itself. Needs full access with nothing held back.

| Parameter | |
| --- | --- |
| `key` | A `rec:…` or `chk:…` key you have already been given. |
| `offset_bytes`, `expected_sha256` | For large files: pass `next_offset_bytes` and `sha256` from the last reply until `next_offset_bytes` is gone. Then check the whole file against `sha256`. |

`status: "unavailable"` means stop: the file may hold a password, be protected or be gone. The reply does not say which.

### `data_catalog`

Shows what kinds of things helloOnce has records about, without the content.

| Parameter | |
| --- | --- |
| `root` | A key to open, such as `scene:health`. Leave it out for everything. |
| `depth` | Default 1. |
| `cursor` | The next page of a slot. |

With full access you get 14 scenes. In each, `slots[]` has what exists, with a `key`, a `status` (`current`, for example) and `as_of`. `no_evidence[]` lists what has no records. That means unknown, not "no".

With `selected` access you only get the category names and `"scope": "records"`. A key that does not exist answers `status: "unknown_key"`, with suggestions.

### `data_changes`

Lists which records changed since you last looked. Made for agents that run on a schedule.

| Parameter | |
| --- | --- |
| `since` | The cursor from last time. Leave it out to start from now. |
| `roots` | Only these catalog keys. |
| `limit` | Changes per page. Default 100. |
| `exclude_source_agents` | Same as in `data_search`. |

Call it once with no arguments and store `cursor`. Next time, pass it as `since`:

```json
{
  "cursor": "~xa32bf7…",
  "changes": [{
    "key": "rec:bbf6ee…",
    "status": "current",
    "slots": ["scene:people/circle"],
    "category": "calendar",
    "kind": "document_fact",
    "at": "2027-01-08T11:00:00+00:00"
  }],
  "slots_changed": ["scene:people/circle"],
  "more": false
}
```

- `status` is `current`, `history` (a newer record replaced it) or `removed`.
- There is no content here. Fetch the keys you need with `data_get`.
- `more: true`: call again now with the new cursor.
- `reset: true`: your cursor no longer works, for example because your access changed. Drop what you kept and start again. No error is raised.
- For now, something an agent just added with `data_add` does not show up here. Its removal does.

### `data_sources`

Checks the evidence behind one record.

| Parameter | |
| --- | --- |
| `record_id` | The record's `key` or `framework_id`. |
| `user_id` | `"me"` |

`sources[].verified` is `true` when the original is still there and unchanged. `review_status` is `pending` until the owner confirms the record. You do not get file names, paths or the original. Needs full access.

### `data_handoff`

Picks up a conversation the user had in another agent. Use it only when they ask.

| Parameter | |
| --- | --- |
| `query` | The user's own words. |
| `cwd` | Your working directory, if you have one. |
| `agent`, `task` | Only if the user named one. |
| `session` | The one the user picked from `candidates`. |
| `before_turn` | Only what came before this turn. |

`status` is `ok` (say what you are continuing, then go on from `summary` or `memory`), `choose` (show `candidates` and let the user pick) or `not_found`. Needs full access, and another agent whose conversations helloOnce keeps.

### `data_login_status`

Asks whether helloOnce has a saved login for one site.

| Parameter | |
| --- | --- |
| `origin` | One HTTPS site with no path: `https://example.org`. |
| `reason`, `use` | One short sentence each. |

`status` is `available_in_wallet` or `no_result`. You never get an account name or a password. Refused for `http://`, for an address with a path, and without full access.

### `data_health`

Says whether helloOnce is reachable and what access you have. No parameters needed. Look at `backends.local.reachable` and [`access`](#what-applies-to-every-tool). It always works, so use it to test a connection.

## Writing back

These three need full access.

### `data_add`

Saves something the user asked you to remember.

```json
{
  "text": "I prefer aisle seats on long flights.",
  "user_id": "me",
  "backend": "local",
  "metadata": {"source": "user_conversation"}
}
```

Keep `framework_id` from the reply. You need it to correct or remove the record. It is unreviewed until the owner confirms it, but other agents with access can already read it, marked as such.

Tell the user what you saved. Do not save guesses or small talk. A password in the text is masked when it is stored, but do not send one.

**Refused when** `backend` is not `"local"`, `user_id` is not the owner's, or `text` is longer than 12,000 characters.

### `data_update`

Corrects something your own connection saved. Takes `record_id` (the full `framework_id`), the new `text`, `user_id` and `backend`. The reply has a **new** `framework_id`. Keep that one.

### `data_delete`

Removes something your own connection saved. Takes `record_id`, `user_id` and `backend`. Answers `deleted: true`.

**Both are refused** for anything your connection did not write, even with full access.

## Connecting data

These four need full access.

### `folder_preview`

Counts the files helloOnce would read in a folder. Changes nothing.

| Parameter | |
| --- | --- |
| `path` | A full path. |
| `include`, `exclude` | Patterns. By default `*.md`, `*.markdown` and `*.txt`, without hidden files. |

Look at `readable` and `skipped`. Refused when the folder does not exist.

### `folder_connect`

Keeps reading a folder from now on. Show the user the preview first.

| Parameter | |
| --- | --- |
| `path`, `include`, `exclude` | Same as above. |
| `name` | How it appears in helloOnce. |
| `interval_seconds` | How often to look: 10 to 86,400. Default 60. |
| `processing` | `verbatim` (default) keeps the text as written. `model` pulls facts out and needs a model. |
| `import_existing` | `false` reads only changes from now on. |

Keep `id`. When a file changes, its old version drops out of search.

### `folder_status`

Reports on one folder (`folder_id`) or all of them. Look at `state` (`syncing`, then `watching`) and `counts`. File names are only shown to the owner.

### `personal_source_register`

Checks the description of a source. **It does not create one.** An agent gets `status: "owner_registration_required"`, because only the owner may receive a write token. [Bring your own data](sources.md#1-register-the-source) shows how the owner does it.

Takes `name`, and optionally `kind`, `description`, `icon`, `function`, `capabilities`, `limits` and `category`.
