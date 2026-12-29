#!/usr/bin/env python3
"""Ask helloOnce one question over MCP and print the facts with their sources.

    ~/.local/bin/helloonce connection-config --name "my-agent" > connection.json     # once; keep it private
    python3 ask.py "When is the pottery class?"

Python 3.9+, standard library only. helloOnce must be running.
"""
import argparse
import json
import sys
import urllib.error
import urllib.request

# The service is on this computer. Go straight to it, so a system proxy never sees the token.
direct = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class MCP:
    """Just enough of MCP over Streamable HTTP: initialize once, then call tools."""

    def __init__(self, url, token):
        self.url, self.next_id = url, 0
        self.headers = {"Authorization": "Bearer " + token, "Content-Type": "application/json",
                        "Accept": "application/json, text/event-stream"}
        self.send("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "ask.py", "version": "1"}})
        self.send("notifications/initialized", notify=True)

    def send(self, method, params=None, notify=False):
        message = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notify:
            self.next_id += 1
            message["id"] = self.next_id
        request = urllib.request.Request(self.url, json.dumps(message).encode(), self.headers)
        with direct.open(request, timeout=120) as response:
            if response.headers.get("mcp-session-id"):
                self.headers["mcp-session-id"] = response.headers["mcp-session-id"]
            body = response.read().decode()
        for line in body.splitlines():                       # the reply is one "data: {...}" line of an event stream
            if line.startswith("data:"):
                reply = json.loads(line[5:])
                if reply.get("id") == self.next_id:
                    return reply

    def call(self, tool, **arguments):
        reply = self.send("tools/call", {"name": tool, "arguments": arguments})
        if "error" in reply or reply["result"].get("isError"):
            sys.exit("helloOnce refused: " + (reply["error"]["message"] if "error" in reply
                                              else reply["result"]["content"][0]["text"]))
        return reply["result"]["structuredContent"]


def main():
    parser = argparse.ArgumentParser(description="Ask helloOnce one question and print the answer with its sources.")
    parser.add_argument("question")
    parser.add_argument("--connection", default="connection.json", help="default: ./connection.json")
    parser.add_argument("--url", default="http://127.0.0.1:8765/mcp/", help="default: %(default)s")
    args = parser.parse_args()
    with open(args.connection, encoding="utf-8") as file:
        token = json.load(file)["token"]
    try:
        wallet = MCP(args.url, token)
    except urllib.error.HTTPError as error:
        sys.exit("The token was refused. The connection may have been removed." if error.code == 401 else str(error))
    except urllib.error.URLError as error:
        sys.exit(f"helloOnce is not answering ({error.reason}). Open the app and try again.")

    row = wallet.call("data_search", user_id="me", questions=[{
        "id": "q1", "need": args.question,
        "reason": "The user asked this question", "use": "Answer the user"}])["questions"][0]
    if row["status"] == "withheld":
        sys.exit("This agent may not read yet. In the helloOnce app, open Connectors > Agents, click this agent\n"
                 "and turn on Read Your Data.")
    if row["status"] != "answered":
        sys.exit("Nothing found. That does not mean it is untrue, only that no record says so.")

    facts = {}                                               # a passage and its record can carry the same text
    for item in row.get("results", []) + row.get("inferred", []):
        mark = item["metadata"].get("fingerprint", item["framework_id"])
        if mark not in facts or "source_name" in item["metadata"]:
            facts[mark] = item
    for item in facts.values():
        meta = item["metadata"]
        source = meta.get("source") or f"{meta.get('category', 'record')}, {meta.get('when', 'undated')}"
        notes = [word for word, true in (("inferred", meta.get("provenance") == "inferred"),
                                         ("not reviewed", meta.get("status") == "candidate_unreviewed")) if true]
        print(f"- {item['text']}\n  source: {source}" + (f" ({', '.join(notes)})" if notes else ""))
        print(f"  key: {meta.get('key', item['framework_id'])}")


if __name__ == "__main__":
    main()
