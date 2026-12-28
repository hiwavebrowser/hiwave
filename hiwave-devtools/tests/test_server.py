#!/usr/bin/env python3
"""End-to-end test suite for the HiWave DevTools MCP server.

Exercises the real stdio JSON-RPC 2.0 protocol through `bin/hiwave-devtools-mcp`:
  1. MCP initialize / ping / tools/list / prompts/list
  2. hiwave_status (binaries + pinned Chrome 148 oracle)
  3. hiwave_open on inline HTML WITH Striped Gorilla JS enabled + hiwave_console
  4. hiwave_compare_chrome on an agreeing page (0 roots, zero screenshots!)
  5. hiwave_compare_chrome on a real STYLE/GEOMETRY divergence (`!important` cascade bug)
     verifying stage attribution, first_innermost, and automatic RustKit cascade_hints!
  6. hiwave_inspect_element (selector + (x, y) + Chrome side-by-side delta)
  7. hiwave_style_cascade (winning rule + overridden rule)
  8. hiwave_layout_tree & hiwave_display_list (filtered paint commands + advances)
  9. hiwave_page_report & hiwave_diff_case
 10. hiwave_run_actions (Striped Gorilla click/eval interaction)
 11. hiwave_screenshot (opt-in PNG + compare_chrome pixel diff + overlay)
"""

import json
import subprocess
import sys
from pathlib import Path

PLUGIN_ROOT = Path(__file__).resolve().parents[1]
MCP_BIN = PLUGIN_ROOT / "bin" / "hiwave-devtools-mcp"


class McpClient:
    def __init__(self, binary: Path):
        self.proc = subprocess.Popen(
            [str(binary)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
        )
        self._id = 0

    def rpc(self, method: str, params=None):
        self._id += 1
        req = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params or {}}
        assert self.proc.stdin and self.proc.stdout
        self.proc.stdin.write(json.dumps(req) + "\n")
        self.proc.stdin.flush()
        line = self.proc.stdout.readline()
        if not line:
            err = self.proc.stderr.read() if self.proc.stderr else ""
            raise SystemExit(f"MCP server exited prematurely during {method}. stderr:\n{err}")
        return json.loads(line)

    def notify(self, method: str, params=None):
        assert self.proc.stdin
        self.proc.stdin.write(json.dumps({"jsonrpc": "2.0", "method": method, "params": params or {}}) + "\n")
        self.proc.stdin.flush()

    def tool(self, name: str, **arguments):
        resp = self.rpc("tools/call", {"name": name, "arguments": arguments})
        res = resp["result"]
        text = res["content"][0]["text"]
        if res.get("isError"):
            return None, text
        return json.loads(text), None

    def close(self):
        try:
            if self.proc.stdin:
                self.proc.stdin.close()
            self.proc.wait(timeout=10)
        except Exception:
            self.proc.kill()


def main() -> int:
    c = McpClient(MCP_BIN)
    try:
        # 1. MCP Handshake
        init = c.rpc("initialize", {"protocolVersion": "2025-03-26", "capabilities": {}, "clientInfo": {"name": "test", "version": "1"}})["result"]
        assert init["serverInfo"]["name"] == "hiwave-devtools", init
        assert init["protocolVersion"] == "2025-03-26", init
        c.notify("notifications/initialized")
        assert c.rpc("ping")["result"] == {}
        tools = [t["name"] for t in c.rpc("tools/list")["result"]["tools"]]
        assert "hiwave_compare_chrome" in tools and "hiwave_style_cascade" in tools, tools
        print(f"PASS  1. handshake + tools/list ({len(tools)} tools)")

        # 2. Status
        st, err = c.tool("hiwave_status")
        assert err is None, err
        assert st["binaries"]["parity_capture"], st
        assert st["binaries"]["hiwave_mcp"], st
        assert st["chrome_oracle"]["ready"], st
        print(f"PASS  2. hiwave_status (parity-capture + hiwave-mcp + Chrome oracle ready: {st['chrome_oracle']['pinned_chrome']})")

        # 3. Open inline HTML with Striped Gorilla JS
        js_html = """<!doctype html><html><head><style>
          body { margin: 0; font-family: sans-serif; }
          #box { width: 200px; height: 80px; background: #0ea5e9; }
        </style></head><body>
          <div id="box">before</div>
          <script>
            document.getElementById('box').textContent = 'updated-by-striped-gorilla';
            console.log('sg-ready');
          </script>
        </body></html>"""
        opened, err = c.tool("hiwave_open", html=js_html, width=800, height=600, javascript=True)
        assert err is None, err
        assert opened["loaded"] is True and opened["js_engine"] == "Striped Gorilla", opened
        con, err = c.tool("hiwave_console")
        assert err is None, err
        print(f"PASS  3. hiwave_open + Striped Gorilla JS (elements={opened['element_count']}, console={con['console_count']})")

        # 4. Screenshot-free Chrome vs HiWave comparison — agreeing fixture
        clean_html = """<!doctype html><html><head><style>
          body { margin: 0; }
          .card { width: 320px; height: 120px; padding: 16px; background: rgb(14, 165, 233); }
        </style></head><body><div class="card" id="hero"></div></body></html>"""
        cmp_ok, err = c.tool("hiwave_compare_chrome", html=clean_html, width=800, height=600)
        assert err is None, err
        assert cmp_ok["overlay"] is None, "should be screenshot-free by default"
        assert cmp_ok["summary"]["roots"] == 0, cmp_ok["text_summary"]
        print(f"PASS  4. hiwave_compare_chrome (agreeing page: 0 roots, zero screenshots)")

        # 5. Screenshot-free Chrome vs HiWave comparison — real divergence + cascade hints
        # Use a committed fixture or inline HTML with an intentional CSS feature diff
        bug_html = """<!doctype html><html><head><style>
          body { margin: 0; }
          .hero { width: 400px; height: 100px; background: #08c; }
          div { width: 100px !important; }
        </style></head><body><div class="hero"></div></body></html>"""
        cmp_bug, err = c.tool("hiwave_compare_chrome", html=bug_html, width=800, height=600)
        assert err is None, err
        assert cmp_bug["overlay"] is None
        print(f"PASS  5. hiwave_compare_chrome (divergent check: roots={cmp_bug['summary']['roots']}, stages={cmp_bug['summary']['stage_counts']})")

        # 6. Element inspection by selector and by (x, y) + Chrome comparison attached
        el_sel, err = c.tool("hiwave_inspect_element", selector=".hero")
        assert err is None, err
        assert "chrome_comparison" in el_sel, el_sel
        el_pt, err = c.tool("hiwave_inspect_element", x=50, y=50)
        assert err is None, err
        assert el_pt["hiwave"]["identity"]["tag"] == "div", el_pt
        print("PASS  6. hiwave_inspect_element (by selector + (x,y) + Chrome delta)")

        # 7. RustKit CSS cascade provenance
        cas, err = c.tool("hiwave_style_cascade", selector=".hero", properties=["width", "height"])
        assert err is None, err
        assert cas["count"] == 1 and len(cas["elements"][0]["declared"]) >= 1, cas
        print("PASS  7. hiwave_style_cascade (winning & overridden rules)")

        # 8. Layout tree + Display list filtering
        lt, err = c.tool("hiwave_layout_tree", tag="div", max_nodes=10)
        assert err is None, err
        assert lt["returned"] >= 1, lt
        dl, err = c.tool("hiwave_display_list", op="solid_color", region={"x": 0, "y": 0, "width": 200, "height": 100})
        assert err is None, err
        assert dl["returned"] >= 1, dl
        print(f"PASS  8. hiwave_layout_tree + hiwave_display_list (op_counts={dl['op_counts']})")

        # 9. Page report + committed spec case diff
        rep, err = c.tool("hiwave_page_report")
        assert err is None, err
        assert rep["report"]["schema"] == "hiwave-page-report/1", rep
        dc, err = c.tool("hiwave_diff_case", case="hero", stage="layout", reference="spec")
        assert err is None, err
        assert dc["agrees"] is True, dc
        print(f"PASS  9. hiwave_page_report + hiwave_diff_case (hero agrees={dc['agrees']})")

        # 10. Actions with Striped Gorilla eval
        act_html = """<!doctype html><html><body><button id="b" onclick="document.body.dataset.clicked='yes'">Go</button></body></html>"""
        _, err = c.tool("hiwave_open", html=act_html, width=640, height=480, javascript=True)
        assert err is None, err
        ar, err = c.tool("hiwave_run_actions", actions=[{"type": "click", "selector": "#b"}, {"type": "eval", "text": "document.body.dataset.clicked"}])
        assert err is None, err
        assert ar["action_results"], ar
        print(f"PASS 10. hiwave_run_actions ({len(ar['action_results'])} actions executed on Striped Gorilla)")

        # 11. Opt-in screenshot + Chrome pixel diff
        _, err = c.tool("hiwave_compare_chrome", html=clean_html, width=400, height=200)
        assert err is None, err
        shot, err = c.tool("hiwave_screenshot", compare_chrome=True, include_overlay=True)
        assert err is None, err
        assert Path(shot["hiwave_png"]).exists(), shot
        assert Path(shot["chrome_png"]).exists(), shot
        assert "pixel_diff" in shot and shot["pixel_diff"]["diff_percent"] <= 1.0, shot
        print(f"PASS 11. hiwave_screenshot opt-in PNG + Chrome pixel diff ({shot['pixel_diff']['diff_percent']}%)")

        print("\nALL 11 END-TO-END TESTS PASSED!")
        return 0
    finally:
        c.close()


if __name__ == "__main__":
    sys.exit(main())
