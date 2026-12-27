"""Minimal MCP streamable-HTTP client for Meko, stdlib only."""
import json, urllib.request, urllib.error, os, sys

URL = "https://mcp.mekodata.ai/mcp"
KEY = open(os.environ.get("MEKO_KEY_FILE", "/tmp/meko_key.txt")).read().strip()


class MCP:
    def __init__(self, url=URL, key=KEY):
        self.url, self.key = url, key
        self.session = None
        self.n = 0

    def _post(self, payload):
        data = json.dumps(payload).encode()
        req = urllib.request.Request(self.url, data=data, method="POST")
        req.add_header("Content-Type", "application/json")
        req.add_header("Accept", "application/json, text/event-stream")
        req.add_header("Authorization", f"Bearer {self.key}")
        if self.session:
            req.add_header("Mcp-Session-Id", self.session)
        try:
            resp = urllib.request.urlopen(req, timeout=60)
        except urllib.error.HTTPError as e:
            return {"http_error": e.code, "body": e.read().decode()[:500]}
        sid = resp.headers.get("Mcp-Session-Id")
        if sid:
            self.session = sid
        raw = resp.read().decode()
        ctype = resp.headers.get("Content-Type", "")
        if "text/event-stream" in ctype:
            for line in raw.splitlines():
                if line.startswith("data:"):
                    chunk = line[5:].strip()
                    if chunk:
                        try:
                            return json.loads(chunk)
                        except json.JSONDecodeError:
                            continue
            return {"raw": raw[:500]}
        try:
            return json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            return {"raw": raw[:500]}

    def rpc(self, method, params=None, notify=False):
        self.n += 1
        msg = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            msg["params"] = params
        if not notify:
            msg["id"] = self.n
        return self._post(msg)

    def initialize(self):
        r = self.rpc("initialize", {
            "protocolVersion": "2025-06-18",
            "capabilities": {},
            "clientInfo": {"name": "contextcon-harness", "version": "0.1"},
        })
        self.rpc("notifications/initialized", {}, notify=True)
        return r

    def tools(self):
        return self.rpc("tools/list", {})

    def call(self, name, args):
        return self.rpc("tools/call", {"name": name, "arguments": args})


if __name__ == "__main__":
    m = MCP()
    print("init:", json.dumps(m.initialize())[:400])
    t = m.tools()
    tools = (t.get("result") or {}).get("tools") or []
    print("tool count:", len(tools))
    for x in tools:
        desc = (x.get("description") or "").split("\n")[0][:110]
        print("-", x.get("name"), "|", desc)
    if len(sys.argv) > 1:
        name = sys.argv[1]
        args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
        print(json.dumps(m.call(name, args))[:1500])
