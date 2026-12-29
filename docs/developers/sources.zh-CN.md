# 接入你自己的数据

[English](sources.md) · [快速上手](README.zh-CN.md) · [工具参考](tools.zh-CN.md)

有四种办法，从上往下，用第一个合适的。

| 你的数据 | 用什么 | 你要写什么 |
| --- | --- | --- |
| 文件夹里的文本文件 | [连接文件夹](#文本文件连接文件夹) | 什么都不用写 |
| 发生的事：一次预约、一个成绩、一个快递 | [事件](#事件) | 一个小程序 |
| 整天都在变的读数：温度、进度、开关 | [状态看板](#状态看板) | 一个小程序 |
| 读数，而且想让 helloOnce 替你运行程序 | [插件](#插件) | 一个小程序加一份说明 |

helloOnce 不会来找你的程序要数据。是你的程序在同一台 Mac 上读数据，再发过来。

## 文本文件：连接文件夹

在 App 里：**连接 › 来源 › 添加 › 文件夹**。helloOnce 读 `.md`、`.markdown`、`.txt` 文件，每分钟看一次有没有变化。改了文件，搜索里就换成新版本。

数据经常改动时，这也是最省事的办法：让你的程序重写一个文本文件就行。

## 事件

[`calendar_source.py`](../../examples/calendar_source.py) 是一个完整的例子，不到 100 行。

### 1. 登记来源

```bash
umask 077
~/.local/bin/helloonce register-source --name "我的日历" --kind calendar \
  --description "来自 .ics 文件的日程" > my-calendar.json
```

macOS 会弹窗请你确认，点**允许**。文件里是：

```json
{
  "id": "cf67c8…",
  "name": "我的日历",
  "kind": "calendar",
  "write_token": "fms_…",
  "events_url": "http://127.0.0.1:8765/api/sources/cf67c8…/events",
  "status_url": "http://127.0.0.1:8765/api/sources/cf67c8…/status"
}
```

让你的程序运行时去读它，不要把令牌抄到别处。

令牌只输出一次。同名的来源已经在用时，命令会被拒绝，退出码是 1，而 `>` 这时已经把文件清空了。所以只运行一次，每个来源用不同的文件。

`kind` 决定事件归到哪一类，agent 在每条结果的 `category` 里看到它：

| `kind` | `category` |
| --- | --- |
| `calendar` | `calendar` |
| `email` | `email` |
| `chat` | `chat` |
| `health` | `health` |
| `location` | `location` |
| `files` | `document` |
| `browsing` | `browsing` |
| 其他任何值，包括 `smart_home` 和 `finance` | `other` |

也可以自己起一个：2 到 32 个小写字母、数字、`_` 或 `-`，以字母开头。

### 2. 发一个事件

这一页后面的命令都从那个文件里取地址和令牌：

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
    "text": "读书会：2027-01-08 周五 19:00 到 21:00（UTC+08:00），在海港图书馆。",
    "attributes": {"uid": "book-club"}
  }'
```

```json
{"source_id":"cf67c8…","event_id":"book-club-2027-01-08","job_id":"5a0b1f…","status":"queued","deduplicated":false}
```

几秒后 agent 就能搜到。

| 字段 | |
| --- | --- |
| `event_id` | 你给这个事件的编号，重试时不变。1 到 160 个字母、数字、`.`、`_`、`:`、`-`，以字母或数字开头。 |
| `occurred_at` | 什么时候发生，必须带时区（`Z` 或 `+08:00`）。 |
| `text` | agent 会读到的内容，1 到 12,000 个字符。 |
| `attributes` | 可选的 JSON，最多 16 KB。随原件保存，**搜不到**。 |

数据写进去了，能不能被找到，看这三点：

- **重要的都写进 `text`**，包括完整的日期、时间和时区。搜索结果只给到哪一天，而且按主人的时区算，别的时区晚上的事可能显示成另一天。
- **写事实，不写结论。** 写“体重 70 kg”，不写“体重在好转”。
- **值得记住的一件事发一个事件**，不要一分钟发一个。

### 3. 处理返回

| 状态码 | 意思 | 怎么办 |
| --- | --- | --- |
| `202` | 新事件，收下了 | 继续 |
| `200` | 同一个事件之前发过 | 继续，不会重复写 |
| `400` | 某个字段不对，`detail` 说明是哪个 | 改 |
| `401` | 令牌不对，或主人断开了这个来源 | 停下，不要重试 |
| `403` | 从别的网站的网页里发的，或用了插件的令牌 | 改用程序发 |
| `409` | 这个 `event_id` 已经有了，但内容不同 | 换一个编号 |
| `413` | 超过 64 KB | 拆开 |

helloOnce 没在运行时会连不上，之后把同样的事件再发一次就好。

**重复运行。** `calendar_source.py` 用内容算出 `event_id`。同样的事件得到同样的编号，所以每次把整个文件都发一遍也没关系。

**改动。** 发出去的事件不能改，也不能撤回。会议改了时间，例子会当成新事件发出，旧的还在，agent 两条都会找到。数据经常改动的话，请改用[连接文件夹](#文本文件连接文件夹)。

## 状态看板

给整天都在汇报的设备用。读数放在一块看板上，显示当前的值，不经过模型。每六小时 helloOnce 把变化记下来。

来源和令牌都和上面一样，地址用 `status_url`。

先声明一次你要汇报什么：

```bash
curl -X PUT "$STATUS_URL/series" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"series": [
    {"series": "device.printer.state", "kind": "state", "interval": 60,
     "label": "打印机", "states": ["idle", "printing", "error"]},
    {"series": "home.living.temperature", "kind": "number", "interval": 300,
     "label": "客厅", "unit": "°C", "change": {"step": 1.5, "levels": [28]}}
  ]}'
```

```json
{"series":2}
```

再发读数：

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

agent 用 `data_get` 一组一组地读，前提是它的**读取你的资料**已打开：

```text
data_get(user_id="me", key="status:now:home")
```

返回的 `text` 里是每个读数的名字、当前的值，以及是多久以前的。

| 声明里的字段 | |
| --- | --- |
| `series` | 两到五段小写单词，用点连起来。第一段决定分组：`device.…` 或 `home.…`。 |
| `kind` | `number`（数字）、`state`（一个小写单词）或 `progress`（0 到 100）。 |
| `interval` | 正常多久汇报一次，单位秒。超过这个时间，值会标成可能过时。 |
| `label`、`unit` | 给人看的名字和单位。 |
| `states` | `state` 可以取哪些词。 |
| `change` | 什么算变化。数字用 `step`（变动达到多少）或 `levels`（越过哪条线），进度用 `marks`。 |
| `track` | 体重这类身体数据填 `"body"`，之后在 `status:now:body` 里读。 |
| `retention` | `keep`、`latest` 或 `days:N`。默认身体数据一直保留，进度只留最新值，其他留十天。 |

- `PUT …/series` 会替换整份声明，每次都要把所有项发全。
- 同一个读数发两次，不会有变化。
- 一次请求里有一个读数不对，整个请求都不存。返回 `400` 和 `code`：`undeclared_series`、`invalid_time`、`invalid_value` 等。

## 插件

插件是一个文件夹，里面有一份说明和一个程序。helloOnce 负责启动程序、给它令牌，停了就再启动。0.2.0 的插件只能发读数，不能发事件。

自带四个：`home-assistant`、`mqtt`、`bambu-lab`、`webhook`。看看它们各需要什么：

```bash
~/.local/bin/helloonce plugin list
```

从模板做一个自己的：

```bash
~/.local/bin/helloonce plugin new ~/my-device
```

你会得到两个文件。`helloonce-plugin.json` 写明它是什么、要用户填什么（`needs`）、什么时候运行（`run`）。`read.py` 读一次设备，把结果发出来：

```python
from helloonce_plugin import declare, need, reading, send

declare([{"series": "device.my_device.power", "kind": "state", "interval": 60, "label": "我的设备"}])
send([reading("device.my_device.power", "on")])
```

模板假设设备会用 JSON 回答 `GET /status`，比如 `{"power": true, "temperature": 23.4}`。手边没有设备？在另一个终端里装一个假的：

```bash
mkdir -p ~/fake-device && cd ~/fake-device
echo '{"power": true, "temperature": 23.4}' > status
python3 -m http.server 8080 --bind 127.0.0.1
```

试运行，什么都不会存：

```bash
~/.local/bin/helloonce plugin check ~/my-device --set url=http://127.0.0.1:8080
```

看有没有 `"ok": true`，以及 `now` 里的值。失败时，`ran.log` 是你的程序打印的内容。没问题就安装、看状态、卸载：

```bash
~/.local/bin/helloonce plugin install ~/my-device --set url=http://127.0.0.1:8080
~/.local/bin/helloonce plugin status my-device
~/.local/bin/helloonce plugin remove my-device
```

| 说明里的 `run` | |
| --- | --- |
| `{"when": "every", "every": 30, "timeout": 20, "argv": ["{python}", "read.py"]}` | 每 30 秒启动一次，读完就退出。 |
| `{"when": "always", "argv": ["{python}", "read.py"]}` | 一直运行，停了会重新启动。 |

类型是 `secret` 的项会存进 macOS 钥匙串。用环境变量传，就不会留在命令里：名叫 `token` 的项，从 `HELLOONCE_NEED_TOKEN` 读取。

只装你信得过的插件。插件就是一个以你的身份运行的程序。

## 令牌和权限

有两种令牌，不要混用。

| 令牌 | 能做 | 不能做 |
| --- | --- | --- |
| 来源令牌 `fms_…` | 往一个来源发事件和读数 | 读任何东西、改设置、用 MCP |
| 连接令牌 `fma_…` | 主人打开**读取你的资料**后，使用 MCP 工具 | 访问 `/api/…`，看原始文件或密码 |

- 每个程序一个来源，每个 agent 一个连接，这样能单独停掉其中一个。
- 令牌放在只有你能读的文件里（`chmod 600`）或钥匙串里，不要放进代码、网址、日志或聊天。
- helloOnce 只监听 `127.0.0.1`，不要把 8765 端口开放到网络上。数据在别的机器上时，把发送程序放在这台 Mac 上，让它去取。

**令牌泄露了？** 在 App 里断开那个来源或 agent，旧令牌立刻失效。然后用同样的名字重新登记，就有新的令牌。重新登记的来源从头算起，以前写的还在，所以只发新的内容，不然同一件事 agent 会找到两遍。

**停掉一个来源**：在 App 的**连接 › 来源 › 自定义**里断开。它的令牌随即失效，已经写进来的记录会保留。**停掉一个 agent**：在**连接 › Agents** 里关掉**读取你的资料**，或直接断开。它已经读到的内容收不回来。
