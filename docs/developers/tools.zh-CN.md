# MCP 工具参考

[English](tools.md) · [快速上手](README.zh-CN.md) · [接入你自己的数据](sources.zh-CN.md)

helloOnce 0.3.3 有一个 MCP 服务 `my-data-wallet`，提供 17 个工具。准确的参数结构以 `tools/list` 为准，这里讲每个工具是干什么的、返回里该看什么。

## 所有工具通用

**`user_id`** 填 `"me"`。工具要求 **`backend`** 时填 `"local"`。

**权限。** 令牌对应你的连接。它能做什么由数据的主人决定，而且随时可能变。当前状态看 `data_health`：

| `data_health` 的 `access` | 能用什么 |
| --- | --- |
| `ask` | 还什么都读不到，`data_search` 返回 `withheld`。自己登记的 agent 从这里开始。 |
| 没有这一项 | 可以读取：本页所有工具。 |
| `full` | `data_search`、`data_get`、`data_open`、`data_catalog`、`data_changes`。主人把**最深能看到哪**调到了**原文**以下，所以不给原话，也不能写回。 |
| `selected` | `data_search`、`data_get`、`data_open`、`data_catalog`、`data_changes`，只限主人以前选过的几类。 |
| `stopped` | 只有 `data_health`。主人关掉了读取。 |
| `reconnect` | 只有 `data_health`。这个 stdio 连接没带有效令牌。 |

主人在 App 的**连接 › Agents** 里用**读取你的资料**开关来允许或停止。改了以后不用重开会话。

**被拒绝时**，工具结果里是 `isError: true` 加一句话。令牌已被移除则是 HTTP `401`。不要循环重试。最常见的一句是：

```text
Information access is limited. The wallet owner can review it in the ledger.
```

**有些东西永远拿不到**，允许读取也一样：密码和其他凭据。原始文件只能用 `data_original` 一件件取，而且得是已经读到过的那一条。

**句子是给人看的。** `usage`、`why`、`source`、`note` 跟着主人的语言，可能是中文也可能是英文。程序里请判断 `status`、`key`、`category`，不要判断句子。

## 读取

### `data_search`

回答一张问题表，给出事实和出处。

| 参数 | |
| --- | --- |
| `questions` | 问题列表。每行必须有 `id`、`need`、`reason`、`use`。 |
| `question` | 代替 `questions`：一句话提问。`access` 是 `ask` 时会被拒绝。 |
| `budget_tokens` | 回复的长度上限。默认每行 8,000，总共最多 32,000。 |
| `force` | `true` 表示这次会话给过的也再给一遍。 |
| `top_k` | 每行最多几条结果，默认 40；通常 `budget_tokens` 先到。 |
| `exclude_source_agents` | `["self"]` 排除你自己的 agent 写的内容，`["codex"]` 排除某一类 agent。 |

每一行还可以带：

| 字段 | |
| --- | --- |
| `time_range` | `{"since": "2027-01-01", "until": "2027-01-31"}`。`until` 只写日期时，包含那一天。 |
| `subject` | 问的是谁，写名字。问主人自己就不填。 |
| `want` | `"list"` 逐页列出所有匹配的记录。还有 `"overview"`、`"fact"`、`"count"`。 |
| `facts_only` | `true` 不要 helloOnce 自己的推断。 |
| `cursor` | 列表的下一页，取自上一次的返回。 |

返回里看这些：

| 字段 | |
| --- | --- |
| `questions[].id`、`.status` | 一行一个结果：`answered`、`already_delivered`、`not_found` 或 `withheld`。 |
| `questions[].results[]` | 事实，内容在 `text`。 |
| `questions[].inferred[]` | 有推断时放这里。转述时要说明是推断。 |
| `results[].metadata.key` | 可以交给 `data_get`。 |
| `.when` | 哪一天（按主人的时区）。具体几点只在 `text` 里。 |
| `.source` | 用文字写的出处。`selected` 权限下换成 `.category`，只说是哪类数据。 |
| `.status` | `candidate_unreviewed` 表示还没人确认。`selected` 权限下没有。 |
| `.source_nature` | 不是平常来路时才有：本人所说、由记录计算得出等。 |
| `.quotes` | 依据的原话，`text` 里已经有的不重复给。 |

从 0.3.0 起，搜索的返回去掉了只有 helloOnce 自己用的字段，比如 `framework_id`、`fingerprint`、`provenance`、`source_name`，省下的地方留给内容。用 `key` 调 `data_get` 可以拿到一条的全部。

同一段文字可能出现两次，一次是原文片段（`chk:…`），一次是记录（`rec:…`）。按文字去重就行，`ask.py` 就是这么做的。

**这些情况会被拒绝**：`questions` 和 `question` 都没给，或者某一行缺了必填的四项之一。`access` 是 `ask` 时还包括：一次问了多行，或用了可选字段。

`access` 是 `ask` 时，返回 `withheld`，原因是 `needs_approval`。请用户打开**读取你的资料**，再问一次。

`selected` 权限下，问到没选的类别，返回的是 `not_found`，和真的没有数据分不出来。

### `data_get`

凭 key 读一条。

| 参数 | |
| --- | --- |
| `key` | 来自搜索结果、目录或变更列表。 |
| `budget_tokens` | 回复的长度上限。 |

| key | 是什么 |
| --- | --- |
| `rec:…` | 一条记录 |
| `chk:…` | 一段原文 |
| `scene:health`、`scene:health/visits` | 目录的一部分 |
| `status:now:device`、`status:now:home`、`status:now:body` | 设备当前的读数 |

看 `result.text` 和 `result.metadata`，和搜索结果一样。`result: null` 表示没有这一条，或者你没有权限，返回里不会说是哪一种。

状态要一组一组地取。只写 `status:now` 只会返回其中一组。

### `data_open`

在主人的 Mac 上用 helloOnce 打开一张照片，或播放一段录音。只在主人要看、要听的时候用。文件不会返回给你。

| 参数 | |
| --- | --- |
| `key` | 已经给过你的 `rec:…` 或 `chk:…`。 |
| `start_seconds`、`end_seconds` | 录音用：放哪一段。都不填时，`chk:…` 放它指的那一段，`rec:…` 放整段录音。 |

`status` 是 `requested`，说明已经交给 App；`viewer_unavailable`，说明没有能打开它的 Mac App；`unavailable`，说明不能打开。

### `data_original`

交出你读过的那条记录背后的原始文件。只在任务需要文件本身时用。需要完整权限，而且没有任何限制。

| 参数 | |
| --- | --- |
| `key` | 已经给过你的 `rec:…` 或 `chk:…`。 |
| `offset_bytes`、`expected_sha256` | 大文件用：把上一次返回的 `next_offset_bytes` 和 `sha256` 传回来，直到不再有 `next_offset_bytes`，再用 `sha256` 核对整个文件。 |

`status: "unavailable"` 就到此为止：文件里可能有密码、受保护，或者已经不在了。返回里不会说是哪一种。

### `data_catalog`

看 helloOnce 有哪些方面的记录，不含内容。

| 参数 | |
| --- | --- |
| `root` | 要打开的 key，比如 `scene:health`。不填就是全部。 |
| `depth` | 默认 1。 |
| `cursor` | 某一项的下一页。 |

可以读取时返回 14 个场景。每个场景里，`slots[]` 是已有的内容，带 `key`、`status`（比如 `current`）和 `as_of`；`no_evidence[]` 是没有记录的部分，意思是不知道，不是没有。

`selected` 权限下只给类别名和 `"scope": "records"`。key 不存在时返回 `status: "unknown_key"`，并给出相近的 key。

### `data_changes`

列出上次之后变了哪些记录，给定时运行的 agent 用。

| 参数 | |
| --- | --- |
| `since` | 上次拿到的 cursor。不填就从现在开始。 |
| `roots` | 只看这些目录 key。 |
| `limit` | 每页多少条，默认 100。 |
| `exclude_source_agents` | 同 `data_search`。 |

先不带参数调一次，把 `cursor` 存下来，下次作为 `since` 传回去：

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

- `status` 是 `current`、`history`（被新记录取代）或 `removed`（已删除）。
- 这里没有内容，需要哪条就用 `data_get` 取。
- `more: true`：马上用新 cursor 再调一次。
- `reset: true`：原来的 cursor 失效了，比如权限变过。丢掉之前存的，重新开始。这种情况不会报错。
- 目前，agent 刚用 `data_add` 写的内容不会出现在这里，删除会。

### `data_sources`

核对一条记录的证据。

| 参数 | |
| --- | --- |
| `record_id` | 记录的 `key` 或 `framework_id`。 |
| `user_id` | `"me"` |

`sources[].verified` 为 `true`，说明原件还在而且没变过。主人确认之前，`review_status` 是 `pending`。不会给你文件名、路径或原件。需要主人允许读取。

### `data_handoff`

接着聊用户在另一个 agent 里的对话。只在用户要求时用。

| 参数 | |
| --- | --- |
| `query` | 用户的原话。 |
| `cwd` | 你的工作目录，有就填。 |
| `agent`、`task` | 用户点了名才填。 |
| `session` | 用户从 `candidates` 里选的那个。 |
| `before_turn` | 只要这一轮之前的内容。 |

`status` 有三种：`ok`（先说清楚接的是哪段对话，再根据 `summary` 或 `memory` 继续）、`choose`（把 `candidates` 给用户选）、`not_found`。需要主人允许读取，而且 helloOnce 收着另一个 agent 的对话。

### `data_login_status`

问 helloOnce 里有没有某个网站的登录信息。

| 参数 | |
| --- | --- |
| `origin` | 一个 HTTPS 网站，不带路径：`https://example.org`。 |
| `reason`、`use` | 各写一句短话。 |

`status` 是 `available_in_wallet` 或 `no_result`。不会给你账号名或密码。用了 `http://`、带了路径、或主人没允许读取，都会被拒绝。

### `data_health`

看 helloOnce 是否在运行、你有什么权限。不用填参数。看 `backends.local.reachable` 和 [`access`](#所有工具通用)。它在任何权限下都能用，适合拿来测连接。

## 写回

下面三个都需要主人允许读取。

### `data_add`

用户让你记住什么时，用它存。

```json
{
  "text": "我坐长途飞机喜欢靠过道。",
  "user_id": "me",
  "backend": "local",
  "metadata": {"source": "user_conversation"}
}
```

返回的 `framework_id` 要留好，更正和删除都靠它。主人确认之前它算未核实，但其他有权限的 agent 已经能读到，会带着未核实的标记。

存了什么要告诉用户。猜测和闲聊不要存。文字里的密码存进去时会被遮住，但还是不要发。

**这些情况会被拒绝**：`backend` 不是 `"local"`，`user_id` 不是主人的，或者 `text` 超过 12,000 个字符。

### `data_update`

更正你这个连接写过的内容。参数是 `record_id`（完整的 `framework_id`）、新的 `text`、`user_id`、`backend`。返回的 `framework_id` 是**新的**，以后用新的。

### `data_delete`

删除你这个连接写过的内容。参数是 `record_id`、`user_id`、`backend`。返回 `deleted: true`。

不是你这个连接写的，**这两个都会拒绝**，允许读取也不行。

## 接入数据

下面四个都需要主人允许读取。

### `folder_preview`

数一数 helloOnce 会读文件夹里的多少文件。不改动任何东西。

| 参数 | |
| --- | --- |
| `path` | 完整路径。 |
| `include`、`exclude` | 匹配规则。默认读 `*.md`、`*.markdown`、`*.txt`，跳过隐藏文件。 |

看 `readable` 和 `skipped`。文件夹不存在会被拒绝。

### `folder_connect`

从现在起一直读一个文件夹。先把预览结果给用户看。

| 参数 | |
| --- | --- |
| `path`、`include`、`exclude` | 同上。 |
| `name` | 在 helloOnce 里显示的名字。 |
| `interval_seconds` | 多久看一次，10 到 86,400，默认 60。 |
| `processing` | `verbatim`（默认）原样保存文字。`model` 会提取事实，需要模型。 |
| `import_existing` | `false` 表示只读以后的变化。 |

留好 `id`。文件改了，旧版本就不再出现在搜索里。

### `folder_status`

看某个文件夹（`folder_id`）或全部文件夹的情况。看 `state`（先是 `syncing`，然后 `watching`）和 `counts`。文件名只有主人能看。

### `personal_source_register`

检查一个来源的介绍写得对不对。**它不会真的登记。** agent 调用时返回 `status: "owner_registration_required"`，因为写入令牌只能交给主人。主人怎么登记，见[接入你自己的数据](sources.zh-CN.md#1-登记来源)。

参数是 `name`，可选 `kind`、`description`、`icon`、`function`、`capabilities`、`limits`、`category`。
