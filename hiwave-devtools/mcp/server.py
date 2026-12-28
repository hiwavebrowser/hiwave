#!/usr/bin/env python3
"""HiWave DevTools MCP Server — Universal stdio JSON-RPC 2.0 MCP server.

Gives AI agents (Antigravity, Claude Code, Claude Desktop, Cursor, Codex,
Gemini CLI, VS Code, etc.) structured, introspection-first control over the
HiWave browser (RustKit rendering engine + Striped Gorilla JS engine) and
one-call, screenshot-free visual rendering comparison against Chrome.

Architecture:
  - Drives HiWave's `parity-capture` (RustKit + Striped Gorilla JS) for full
    URL/file/inline-HTML rendering, element diagnostics, layout, display list,
    page health reports, JS console/script telemetry, and user actions.
  - Keeps a persistent in-process `hiwave-mcp` Rust daemon alive for instant
    CSS cascade provenance (winning rule + specificity + overridden rules) and
    committed case diffs.
  - Runs HiWave's pinned Chrome oracle (`tools/inspector/chrome_records.mjs`)
    and `tools/inspector/inspector_diff.py` in parallel with HiWave to pinpoint
    the exact stage (DOM -> STYLE -> GEOMETRY -> PAINT) and innermost root
    element where rendering diverges — without excessive screenshots.
  - Can also launch the visible macOS HiWave desktop browser when requested.

Protocol: newline-delimited JSON-RPC 2.0 on stdin/stdout.
All diagnostics go strictly to stderr so stdout stays clean for MCP.
"""

from __future__ import annotations

import atexit
import concurrent.futures
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVER_NAME = "hiwave-devtools"
SERVER_VERSION = "1.0.0"
SUPPORTED_PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
DEFAULT_PROTOCOL = "2024-11-05"

DEFAULT_PINNED_CHROME = (
    Path.home()
    / "Repos"
    / "hiwave"
    / "hiwave-macos"
    / ".browsers"
    / "chrome"
    / "mac_arm-148.0.7778.216"
    / "chrome-mac-arm64"
    / "Google Chrome for Testing.app"
    / "Contents"
    / "MacOS"
    / "Google Chrome for Testing"
)


def log(msg: str) -> None:
    sys.stderr.write(f"[hiwave-devtools-mcp] {msg}\n")
    sys.stderr.flush()


# ---------------------------------------------------------------------------
# Environment & binary discovery
# ---------------------------------------------------------------------------


def find_hiwave_repo() -> Path:
    env_repo = os.environ.get("HIWAVE_REPO")
    if env_repo:
        p = Path(env_repo).expanduser().resolve()
        if p.is_dir():
            return p
    sibling_macos = Path(__file__).resolve().parents[2] / "hiwave-macos"
    for candidate in (
        sibling_macos,
        Path.home() / "repos" / "hiwave-macos",
        Path.home() / "Repos" / "hiwave-macos",
        Path.home() / "Repos" / "hiwave" / "hiwave-macos",
    ):
        if candidate.is_dir() and (candidate / "Cargo.toml").exists():
            return candidate.resolve()
    return (Path.home() / "repos" / "hiwave-macos").resolve()


def freshest_existing(paths: List[Path]) -> Optional[Path]:
    existing = [p for p in paths if p.is_file() and os.access(p, os.X_OK)]
    if not existing:
        return None
    existing.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return existing[0]


def find_parity_capture(repo: Path) -> Optional[Path]:
    env_bin = os.environ.get("HIWAVE_PARITY_CAPTURE_BIN")
    if env_bin:
        p = Path(env_bin).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return freshest_existing(
        [
            repo / "target" / "parity" / "parity-capture",
            repo / "target" / "release" / "parity-capture",
            repo / "target" / "debug" / "parity-capture",
        ]
    )


def find_hiwave_mcp_bin(repo: Path) -> Optional[Path]:
    env_bin = os.environ.get("HIWAVE_MCP_BIN")
    if env_bin:
        p = Path(env_bin).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return p
    return freshest_existing(
        [
            repo / "target" / "parity" / "hiwave-mcp",
            repo / "target" / "release" / "hiwave-mcp",
            repo / "target" / "debug" / "hiwave-mcp",
        ]
    )


def find_hiwave_app_bin(repo: Path) -> Optional[Path]:
    env_bin = os.environ.get("HIWAVE_APP_BIN")
    if env_bin:
        p = Path(env_bin).expanduser()
        if p.exists():
            return p
    return freshest_existing(
        [
            repo / "target" / "release" / "hiwave",
            repo / "target" / "debug" / "hiwave",
            Path("/Applications/HiWave.app/Contents/MacOS/hiwave"),
        ]
    )


def find_pinned_chrome(repo: Path) -> Optional[Path]:
    env_chrome = os.environ.get("PARITY_CHROME_PATH")
    if env_chrome:
        p = Path(env_chrome).expanduser()
        if p.is_file() and os.access(p, os.X_OK):
            return p
    candidates = [
        repo
        / ".browsers"
        / "chrome"
        / "mac_arm-148.0.7778.216"
        / "chrome-mac-arm64"
        / "Google Chrome for Testing.app"
        / "Contents"
        / "MacOS"
        / "Google Chrome for Testing",
        DEFAULT_PINNED_CHROME,
    ]
    for c in candidates:
        if c.is_file() and os.access(c, os.X_OK):
            return c
    return None


def find_node() -> Optional[str]:
    env_node = os.environ.get("HIWAVE_NODE")
    if env_node and Path(env_node).is_file():
        return env_node
    found = shutil.which("node")
    if found:
        return found
    for c in ("/opt/homebrew/bin/node", "/usr/local/bin/node"):
        if Path(c).is_file():
            return c
    return None


def find_cargo() -> Optional[str]:
    found = shutil.which("cargo")
    if found:
        return found
    c = Path.home() / ".cargo" / "bin" / "cargo"
    return str(c) if c.is_file() else None


# ---------------------------------------------------------------------------
# Persistent bridge to in-process Rust `hiwave-mcp` daemon
# ---------------------------------------------------------------------------


class HiwaveMcpBridge:
    """Maintains a persistent `hiwave-mcp` stdio child process for fast
    cascade provenance (`hiwave_style`) and spec case diffs (`hiwave_diff`).
    """

    def __init__(self, repo: Path):
        self.repo = repo
        self.proc: Optional[subprocess.Popen] = None
        self.bin_path: Optional[Path] = None
        self.bin_mtime: float = 0.0
        self._id = 0
        self._lock = threading.Lock()
        self._loaded_key: Optional[Tuple[str, int, int]] = None

    def close(self) -> None:
        if self.proc is not None:
            try:
                if self.proc.stdin:
                    self.proc.stdin.close()
                self.proc.wait(timeout=3)
            except Exception:
                try:
                    self.proc.kill()
                except Exception:
                    pass
            self.proc = None
            self._loaded_key = None

    def _ensure_started(self) -> Tuple[bool, Optional[str]]:
        bin_path = find_hiwave_mcp_bin(self.repo)
        if not bin_path:
            return (
                False,
                "hiwave-mcp binary not built yet — run hiwave_build(targets=['hiwave-mcp']) "
                "or `cargo build -p hiwave-mcp` in the HiWave repo.",
            )
        mtime = bin_path.stat().st_mtime
        if (
            self.proc is not None
            and self.proc.poll() is None
            and self.bin_path == bin_path
            and self.bin_mtime == mtime
        ):
            return True, None

        self.close()
        self.bin_path = bin_path
        self.bin_mtime = mtime
        env = os.environ.copy()
        env.setdefault("HIWAVE_MCP_CASES", str(self.repo / "crates" / "hiwave-mcp" / "cases"))
        self.proc = subprocess.Popen(
            [str(bin_path)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            bufsize=1,
            env=env,
        )
        # Handshake
        resp, err = self._rpc("initialize", {"protocolVersion": DEFAULT_PROTOCOL, "capabilities": {}, "clientInfo": {"name": SERVER_NAME, "version": SERVER_VERSION}})
        if err:
            self.close()
            return False, f"hiwave-mcp handshake failed: {err}"
        self._notify("notifications/initialized", {})
        return True, None

    def _notify(self, method: str, params: Dict[str, Any]) -> None:
        assert self.proc and self.proc.stdin
        msg = json.dumps({"jsonrpc": "2.0", "method": method, "params": params})
        self.proc.stdin.write(msg + "\n")
        self.proc.stdin.flush()

    def _rpc(self, method: str, params: Dict[str, Any]) -> Tuple[Optional[Any], Optional[str]]:
        assert self.proc and self.proc.stdin and self.proc.stdout
        self._id += 1
        req = {"jsonrpc": "2.0", "id": self._id, "method": method, "params": params}
        try:
            self.proc.stdin.write(json.dumps(req) + "\n")
            self.proc.stdin.flush()
            line = self.proc.stdout.readline()
        except Exception as e:
            return None, f"hiwave-mcp I/O error: {e}"
        if not line:
            stderr_tail = ""
            try:
                if self.proc.stderr:
                    stderr_tail = self.proc.stderr.read()[-800:]
            except Exception:
                pass
            return None, f"hiwave-mcp closed stream unexpectedly. stderr: {stderr_tail}"
        try:
            payload = json.loads(line)
        except json.JSONDecodeError as e:
            return None, f"invalid JSON from hiwave-mcp: {e}"
        if "error" in payload:
            return None, payload["error"].get("message", str(payload["error"]))
        return payload.get("result"), None

    def call_tool(self, name: str, arguments: Dict[str, Any]) -> Tuple[Optional[Any], Optional[str]]:
        with self._lock:
            ok, err = self._ensure_started()
            if not ok:
                return None, err
            result, err = self._rpc("tools/call", {"name": name, "arguments": arguments})
            if err:
                return None, err
            if not isinstance(result, dict):
                return result, None
            content = result.get("content") or []
            text = content[0].get("text", "") if content and isinstance(content[0], dict) else ""
            if result.get("isError"):
                return None, text or "hiwave-mcp tool error"
            try:
                return json.loads(text), None
            except json.JSONDecodeError:
                return text, None

    def sync_html_file(self, html_path: Path, width: int, height: int) -> Tuple[bool, Optional[str]]:
        key = (str(html_path.resolve()), width, height)
        if self._loaded_key == key and self.proc is not None and self.proc.poll() is None:
            return True, None
        _, err = self.call_tool("hiwave_open", {"path": str(html_path), "width": width, "height": height})
        if err:
            return False, err
        self._loaded_key = key
        return True, None


# ---------------------------------------------------------------------------
# Helpers: selector parsing, layout/display-list filtering, PPM->PNG
# ---------------------------------------------------------------------------


def extract_simple_selector(oracle_or_structural: str) -> Optional[str]:
    """Convert an oracle/structural selector to the leaf simple selector that
    RustKit's `hiwave_style` accepts (`tag`, `.class`, `#id`, `tag.class`).
    """
    if not oracle_or_structural:
        return None
    leaf = oracle_or_structural.split(">")[-1].strip()
    # Strip pseudo-classes like :nth-of-type(2) or :nth-child(1)
    leaf = re.sub(r":[a-zA-Z0-9_-]+(\([^)]*\))?", "", leaf).strip()
    if not leaf:
        return None
    if leaf.startswith("#"):
        return leaf.split()[0].split(".")[0]
    # Keep at most tag + first class (RustKit simple selector)
    parts = [p for p in re.split(r"\s+", leaf) if p]
    if not parts:
        return None
    token = parts[0]
    if "." in token:
        segs = token.split(".")
        tag = segs[0]
        cls = segs[1] if len(segs) > 1 else ""
        if tag and cls:
            return f"{tag}.{cls}"
        if cls:
            return f".{cls}"
    if re.fullmatch(r"[a-zA-Z0-9_-]+", token):
        return token
    return None


def rects_intersect(a: Dict[str, Any], b: Dict[str, Any]) -> bool:
    ax = float(a.get("x", 0))
    ay = float(a.get("y", 0))
    aw = float(a.get("width", a.get("w", 0)))
    ah = float(a.get("height", a.get("h", 0)))
    bx = float(b.get("x", 0))
    by = float(b.get("y", 0))
    bw = float(b.get("width", b.get("w", 0)))
    bh = float(b.get("height", b.get("h", 0)))
    return (ax < bx + bw) and (ax + aw > bx) and (ay < by + bh) and (ay + ah > by)


def command_rect(cmd: Dict[str, Any]) -> Optional[Dict[str, float]]:
    if isinstance(cmd.get("rect"), dict):
        return cmd["rect"]
    if isinstance(cmd.get("bounds"), dict):
        return cmd["bounds"]
    if "x" in cmd and "y" in cmd:
        w = cmd.get("width")
        if w is None and isinstance(cmd.get("advances"), list):
            w = sum(float(v) for v in cmd["advances"])
        h = cmd.get("height", cmd.get("font_size", 16.0))
        return {"x": float(cmd["x"]), "y": float(cmd["y"]), "width": float(w or 0), "height": float(h or 0)}
    return None


def filter_layout_tree(
    node: Dict[str, Any],
    selector: Optional[str] = None,
    tag: Optional[str] = None,
    min_width: Optional[float] = None,
    min_height: Optional[float] = None,
    max_depth: int = 4,
    max_nodes: int = 80,
) -> Dict[str, Any]:
    """Prune and optionally filter a RustKit layout tree so it stays compact."""
    tag_l = tag.lower() if tag else None
    sel_l = selector.lower() if selector else None

    def matches_filter(n: Dict[str, Any]) -> bool:
        if tag_l and str(n.get("tag", "")).lower() != tag_l:
            return False
        if sel_l:
            cand = " ".join(
                str(n.get(k) or "")
                for k in ("selector", "oracle_key", "tag", "id", "class")
            ).lower()
            if sel_l not in cand:
                return False
        box = n.get("border_box") or n.get("content_rect") or {}
        if min_width is not None and float(box.get("width", 0)) < min_width:
            return False
        if min_height is not None and float(box.get("height", 0)) < min_height:
            return False
        return True

    def compact_node(n: Dict[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        for k in (
            "type",
            "box_type",
            "tag",
            "id",
            "class",
            "selector",
            "text",
            "display",
            "position",
            "border_box",
            "content_rect",
            "padding_box",
            "visual_border_box",
        ):
            if k in n and n[k] is not None:
                v = n[k]
                if k == "text" and isinstance(v, str) and len(v) > 80:
                    v = v[:77] + "..."
                out[k] = v
        return out

    has_query = any(x is not None for x in (selector, tag, min_width, min_height))
    if has_query:
        hits: List[Dict[str, Any]] = []
        total_matches = 0

        def walk_search(n: Dict[str, Any], depth: int) -> None:
            nonlocal total_matches
            if matches_filter(n):
                total_matches += 1
                if len(hits) < max_nodes:
                    c = compact_node(n)
                    c["depth"] = depth
                    c["child_count"] = len(n.get("children") or [])
                    hits.append(c)
            for ch in n.get("children") or []:
                if isinstance(ch, dict):
                    walk_search(ch, depth + 1)

        walk_search(node, 0)
        return {
            "mode": "filtered_matches",
            "total_matches": total_matches,
            "returned": len(hits),
            "truncated": total_matches > len(hits),
            "matches": hits,
        }

    # Tree summary bounded by max_depth and max_nodes
    emitted = 0
    truncated = False

    def walk_tree(n: Dict[str, Any], depth: int) -> Optional[Dict[str, Any]]:
        nonlocal emitted, truncated
        if emitted >= max_nodes:
            truncated = True
            return None
        emitted += 1
        out = compact_node(n)
        children = n.get("children") or []
        if children:
            if depth >= max_depth:
                out["children_omitted"] = len(children)
            else:
                kept = []
                for ch in children:
                    if isinstance(ch, dict):
                        sub = walk_tree(ch, depth + 1)
                        if sub is None:
                            out["children_truncated"] = True
                            break
                        kept.append(sub)
                if kept:
                    out["children"] = kept
        return out

    tree = walk_tree(node, 0)
    return {
        "mode": "tree",
        "returned_nodes": emitted,
        "truncated": truncated,
        "max_depth": max_depth,
        "root": tree,
    }


def convert_ppm_to_png(
    ppm_path: Path,
    png_path: Path,
    crop: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    from PIL import Image

    with Image.open(ppm_path) as img:
        orig_size = img.size
        if crop:
            x = max(0, int(crop.get("x", 0)))
            y = max(0, int(crop.get("y", 0)))
            w = int(crop.get("width", orig_size[0] - x))
            h = int(crop.get("height", orig_size[1] - y))
            box = (x, y, min(orig_size[0], x + max(1, w)), min(orig_size[1], y + max(1, h)))
            img = img.crop(box)
        png_path.parent.mkdir(parents=True, exist_ok=True)
        img.save(png_path, format="PNG")
        return {"width": img.size[0], "height": img.size[1], "original_size": list(orig_size)}


def compute_pixel_diff(img_a_path: Path, img_b_path: Path, diff_out: Optional[Path] = None) -> Dict[str, Any]:
    from PIL import Image, ImageChops

    with Image.open(img_a_path).convert("RGB") as a, Image.open(img_b_path).convert("RGB") as b:
        w = min(a.width, b.width)
        h = min(a.height, b.height)
        ac = a.crop((0, 0, w, h))
        bc = b.crop((0, 0, w, h))
        diff = ImageChops.difference(ac, bc)
        # Count pixels where any channel differs by > 2
        px = diff.getdata()
        changed = 0
        total = w * h
        for r, g, bl in px:
            if r > 2 or g > 2 or bl > 2:
                changed += 1
        pct = round((changed / total) * 100.0, 3) if total else 0.0
        out: Dict[str, Any] = {
            "compared_size": [w, h],
            "hiwave_size": [a.width, a.height],
            "chrome_size": [b.width, b.height],
            "changed_pixels": changed,
            "total_pixels": total,
            "diff_percent": pct,
        }
        if diff_out:
            # Side-by-side: HiWave | Diff heatmap (amplified) | Chrome
            amp = diff.point(lambda v: min(255, v * 4))
            canvas = Image.new("RGB", (w * 3, h))
            canvas.paste(ac, (0, 0))
            canvas.paste(amp, (w, 0))
            canvas.paste(bc, (w * 2, 0))
            diff_out.parent.mkdir(parents=True, exist_ok=True)
            canvas.save(diff_out, format="PNG")
            out["side_by_side_path"] = str(diff_out)
        return out


# ---------------------------------------------------------------------------
# Active browser session state
# ---------------------------------------------------------------------------


class Session:
    def __init__(self, scratch_dir: Path):
        self.scratch_dir = scratch_dir
        self.target_kind: Optional[str] = None  # "url" | "file" | "html"
        self.target_display: Optional[str] = None
        self.url: Optional[str] = None
        self.html_path: Optional[Path] = None
        self.width: int = 1280
        self.height: int = 800
        self.scale: float = 1.0
        self.javascript: bool = False
        self.live_ms: Optional[int] = None
        self.shield: bool = False
        self.animations: bool = False
        self.actions: Optional[List[Dict[str, Any]]] = None

        # Cached artifact paths for the currently open page
        self.ours_diag_path: Path = scratch_dir / "ours.diagnostics.json"
        self.chrome_diag_path: Path = scratch_dir / "chrome.diagnostics.json"
        self.diff_path: Path = scratch_dir / "inspector.diff.json"
        self.layout_path: Path = scratch_dir / "ours.layout.json"
        self.display_list_path: Path = scratch_dir / "ours.display_list.json"
        self.report_path: Path = scratch_dir / "ours.report.json"
        self.report_text_path: Path = scratch_dir / "ours.report.txt"
        self.console_log_path: Path = scratch_dir / "ours.console.jsonl"
        self.frame_ppm_path: Path = scratch_dir / "ours.frame.ppm"
        self.capture_meta: Dict[str, Any] = {}
        self.last_diff: Optional[Dict[str, Any]] = None
        self.loaded: bool = False

    def clear_stale_outputs(self) -> None:
        for p in (
            self.ours_diag_path,
            self.chrome_diag_path,
            self.diff_path,
            self.layout_path,
            self.display_list_path,
            self.report_path,
            self.report_text_path,
            self.console_log_path,
            self.frame_ppm_path,
        ):
            if p.exists():
                try:
                    p.unlink()
                except OSError:
                    pass
        self.last_diff = None


# ---------------------------------------------------------------------------
# Main MCP Server
# ---------------------------------------------------------------------------


class HiwaveDevtoolsServer:
    def __init__(self) -> None:
        self.repo = find_hiwave_repo()
        self.scratch = Path(tempfile.mkdtemp(prefix="hiwave-devtools-mcp-"))
        self.session = Session(self.scratch)
        self.mcp_bridge = HiwaveMcpBridge(self.repo)
        self._inspector_diff_mod: Optional[Any] = None
        atexit.register(self._cleanup)

    def _cleanup(self) -> None:
        self.mcp_bridge.close()
        try:
            shutil.rmtree(self.scratch, ignore_errors=True)
        except Exception:
            pass

    def _load_inspector_diff(self) -> Any:
        if self._inspector_diff_mod is not None:
            return self._inspector_diff_mod
        insp_dir = self.repo / "tools" / "inspector"
        ed_dir = self.repo / "tools" / "element_diff"
        for d in (str(insp_dir), str(ed_dir)):
            if d not in sys.path:
                sys.path.insert(0, d)
        import inspector_diff  # type: ignore

        self._inspector_diff_mod = inspector_diff
        return inspector_diff

    # ---- Subprocess runners -----------------------------------------------

    def _run_parity_capture(
        self,
        *,
        url: Optional[str] = None,
        html_file: Optional[Path] = None,
        width: int = 1280,
        height: int = 800,
        scale: float = 1.0,
        javascript: bool = False,
        live_ms: Optional[int] = None,
        shield: bool = False,
        animations: bool = False,
        actions: Optional[List[Dict[str, Any]]] = None,
        dump_frame: bool = False,
        diagnose: Optional[List[str]] = None,
        diagnose_at: Optional[List[Tuple[float, float]]] = None,
        timeout_ms: int = 30000,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        bin_path = find_parity_capture(self.repo)
        if not bin_path:
            return (
                None,
                "parity-capture binary not built — call hiwave_build(targets=['parity-capture']) "
                "or run `cargo build --profile parity -p parity-capture` in "
                f"{self.repo}.",
            )

        s = self.session
        cmd: List[str] = [
            str(bin_path),
            "--width",
            str(width),
            "--height",
            str(height),
            "--device-scale",
            str(scale),
            "--timeout-ms",
            str(timeout_ms),
            "--dump-diagnostics",
            str(s.ours_diag_path),
            "--dump-layout",
            str(s.layout_path),
            "--dump-display-list",
            str(s.display_list_path),
            "--report",
            str(s.report_path),
            "--report-text",
            str(s.report_text_path),
            "--event-summary",
            "--console-log",
            str(s.console_log_path),
        ]

        if url:
            cmd += ["--url", url]
        elif html_file:
            cmd += ["--html-file", str(html_file)]
            if javascript:
                cmd.append("--run-inline-scripts")
        else:
            return None, "internal error: neither url nor html_file provided"

        if live_ms is not None and live_ms > 0:
            cmd += ["--live-ms", str(live_ms)]
        if shield:
            cmd.append("--shield")
        if animations:
            cmd.append("--animations")
        if dump_frame:
            cmd += ["--dump-frame", str(s.frame_ppm_path)]
        if actions:
            actions_file = self.scratch / "actions.json"
            actions_file.write_text(json.dumps(actions))
            cmd += ["--actions", str(actions_file)]
        if diagnose:
            for sel in diagnose:
                cmd += ["--diagnose", sel]
        if diagnose_at:
            for x, y in diagnose_at:
                cmd += ["--diagnose-at", f"{x},{y}"]

        # Truncate previous console log so lines belong strictly to this run
        if s.console_log_path.exists():
            try:
                s.console_log_path.unlink()
            except OSError:
                pass

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.repo),
                capture_output=True,
                text=True,
                timeout=max(45, timeout_ms / 1000.0 + 20),
            )
        except subprocess.TimeoutExpired:
            return None, f"parity-capture timed out after {timeout_ms}ms"
        except Exception as e:
            return None, f"failed to run parity-capture: {e}"

        meta: Dict[str, Any] = {}
        stdout_lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
        # parity-capture prints JSON summary on stdout (sometimes preceded by --diagnose JSON)
        for ln in reversed(stdout_lines):
            try:
                parsed = json.loads(ln)
                if isinstance(parsed, dict) and "status" in parsed:
                    meta = parsed
                    break
            except json.JSONDecodeError:
                continue
        if not meta and stdout_lines:
            try:
                meta = json.loads(proc.stdout)
            except json.JSONDecodeError:
                meta = {"raw_stdout": proc.stdout[-1000:]}

        if proc.returncode != 0 and not s.ours_diag_path.exists():
            err_msg = meta.get("error") or proc.stderr[-800:] or proc.stdout[-800:]
            return None, f"parity-capture exited {proc.returncode}: {err_msg}"

        meta["_returncode"] = proc.returncode
        meta["_binary"] = str(bin_path)
        return meta, None

    def _run_chrome_records(
        self,
        target: str,
        out_path: Path,
        *,
        width: int = 1280,
        height: int = 800,
        scale: float = 1.0,
        settle_ms: int = 1500,
        max_elements: int = 5000,
        keep_query: bool = False,
    ) -> Tuple[Optional[Dict[str, Any]], Optional[str]]:
        node = find_node()
        if not node:
            return None, "node executable not found; install Node.js or set HIWAVE_NODE"
        script = self.repo / "tools" / "inspector" / "chrome_records.mjs"
        if not script.is_file():
            return None, f"Chrome oracle script not found at {script}"

        env = os.environ.copy()
        pinned = find_pinned_chrome(self.repo)
        if pinned:
            env["PARITY_CHROME_PATH"] = str(pinned)

        cmd = [
            node,
            str(script),
            target,
            str(out_path),
            "--width",
            str(width),
            "--height",
            str(height),
            "--scale",
            str(scale),
            "--settle",
            str(settle_ms),
            "--max-elements",
            str(max_elements),
        ]
        if keep_query:
            cmd.append("--keep-query")

        try:
            proc = subprocess.run(
                cmd,
                cwd=str(self.repo),
                env=env,
                capture_output=True,
                text=True,
                timeout=60,
            )
        except subprocess.TimeoutExpired:
            return None, "Chrome oracle (chrome_records.mjs) timed out after 60s"
        except Exception as e:
            return None, f"failed to run Chrome oracle: {e}"

        meta: Dict[str, Any] = {}
        for ln in reversed(proc.stdout.splitlines()):
            ln = ln.strip()
            if ln.startswith("{"):
                try:
                    meta = json.loads(ln)
                    break
                except json.JSONDecodeError:
                    pass
        if proc.returncode != 0 and not out_path.exists():
            return None, f"Chrome oracle failed ({proc.returncode}): {meta.get('error') or proc.stderr[-600:]}"
        meta["pinned_chrome_used"] = str(pinned) if pinned else "playwright-bundled"
        return meta, None

    def _run_chrome_screenshot(
        self, target: str, out_png: Path, width: int, height: int, settle_ms: int = 1500
    ) -> Tuple[bool, Optional[str]]:
        node = find_node()
        if not node:
            return False, "node not found"
        script = self.repo / "tools" / "parity_oracle" / "element_rects.mjs"
        if not script.is_file():
            return False, f"element_rects.mjs not found at {script}"
        env = os.environ.copy()
        pinned = find_pinned_chrome(self.repo)
        if pinned:
            env["PARITY_CHROME_PATH"] = str(pinned)
        tmp_json = self.scratch / "chrome.rects.json"
        cmd = [
            node,
            str(script),
            target,
            str(tmp_json),
            str(width),
            str(height),
            str(settle_ms),
            "--png",
            str(out_png),
        ]
        try:
            proc = subprocess.run(cmd, cwd=str(self.repo), env=env, capture_output=True, text=True, timeout=60)
        except Exception as e:
            return False, f"Chrome screenshot failed: {e}"
        if not out_png.exists():
            return False, f"Chrome screenshot did not write {out_png}: {proc.stderr[-500:]}"
        return True, None

    def _resolve_target_args(self, args: Dict[str, Any]) -> Tuple[Optional[str], Optional[Path], str, str, Optional[str]]:
        """Parse (url | path | html). Returns (url, html_path, kind, display, error)."""
        url = args.get("url")
        path_arg = args.get("path")
        html = args.get("html")
        provided = sum(1 for v in (url, path_arg, html) if v is not None)
        if provided > 1:
            return None, None, "", "", "pass only one of `url`, `path`, or `html`"
        if provided == 0:
            return None, None, "", "", "one of `url`, `path`, or `html` is required"
        if url is not None:
            return str(url), None, "url", str(url), None
        if path_arg is not None:
            p = Path(str(path_arg)).expanduser()
            if not p.is_absolute():
                # Resolve relative to HiWave repo first if it exists there
                repo_rel = self.repo / p
                p = repo_rel if repo_rel.exists() else p.resolve()
            if not p.is_file():
                return None, None, "", "", f"HTML file not found: {p}"
            return None, p, "file", str(p), None
        # Inline HTML -> materialize into scratch file so BOTH HiWave & Chrome load the exact same bytes
        inline_file = self.scratch / "inline_page.html"
        inline_file.write_text(str(html), encoding="utf-8")
        return None, inline_file, "html", "<inline-html>", None

    def _read_console_entries(self, level: Optional[str] = None, limit: int = 50) -> List[Dict[str, Any]]:
        p = self.session.console_log_path
        if not p.exists():
            return []
        entries: List[Dict[str, Any]] = []
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            try:
                rec = json.loads(ln)
            except json.JSONDecodeError:
                rec = {"raw": ln}
            if level and str(rec.get("level", "")).lower() != level.lower():
                continue
            entries.append(rec)
        return entries[-limit:] if limit > 0 else entries

    def _read_report_summary(self) -> Optional[Dict[str, Any]]:
        if not self.session.report_path.exists():
            return None
        try:
            rep = json.loads(self.session.report_path.read_text(encoding="utf-8"))
        except Exception:
            return None
        return {
            "document_height": rep.get("document_height"),
            "elements": rep.get("elements"),
            "covering_count": len(rep.get("covering") or []),
            "ranked_causes": (rep.get("ranked") or [])[:5],
            "root_styles": rep.get("root_styles"),
        }

    # ---- MCP Tool Handlers ------------------------------------------------

    def tool_status(self, _args: Dict[str, Any]) -> Dict[str, Any]:
        pc = find_parity_capture(self.repo)
        hm = find_hiwave_mcp_bin(self.repo)
        app = find_hiwave_app_bin(self.repo)
        chrome = find_pinned_chrome(self.repo)
        node = find_node()
        s = self.session
        return {
            "repo": str(self.repo),
            "repo_exists": self.repo.is_dir(),
            "binaries": {
                "parity_capture": str(pc) if pc else None,
                "hiwave_mcp": str(hm) if hm else None,
                "hiwave_app": str(app) if app else None,
            },
            "chrome_oracle": {
                "node": node,
                "pinned_chrome": str(chrome) if chrome else None,
                "chrome_records_script": str(self.repo / "tools" / "inspector" / "chrome_records.mjs"),
                "ready": bool(node and (self.repo / "tools" / "inspector" / "chrome_records.mjs").is_file()),
            },
            "session": {
                "loaded": s.loaded,
                "target_kind": s.target_kind,
                "target": s.target_display,
                "viewport": [s.width, s.height],
                "scale": s.scale,
                "javascript": s.javascript,
                "has_chrome_comparison": s.last_diff is not None,
            },
        }

    def tool_open(self, args: Dict[str, Any]) -> Dict[str, Any]:
        url, html_path, kind, display, err = self._resolve_target_args(args)
        if err:
            raise ValueError(err)

        width = int(args.get("width", 1280))
        height = int(args.get("height", 800))
        scale = float(args.get("scale", 1.0))
        # Default JS on for URLs (Striped Gorilla runs web pages); configurable for HTML/files
        javascript = bool(args.get("javascript", kind == "url"))
        live_ms = args.get("live_ms")
        live_ms = int(live_ms) if live_ms is not None else None
        shield = bool(args.get("shield", False))
        animations = bool(args.get("animations", False))
        actions = args.get("actions")
        timeout_ms = int(args.get("timeout_ms", 30000))

        s = self.session
        s.clear_stale_outputs()
        s.target_kind = kind
        s.target_display = display
        s.url = url
        s.html_path = html_path
        s.width = width
        s.height = height
        s.scale = scale
        s.javascript = javascript
        s.live_ms = live_ms
        s.shield = shield
        s.animations = animations
        s.actions = actions

        meta, run_err = self._run_parity_capture(
            url=url,
            html_file=html_path,
            width=width,
            height=height,
            scale=scale,
            javascript=javascript,
            live_ms=live_ms,
            shield=shield,
            animations=animations,
            actions=actions,
            dump_frame=False,  # Screenshot-free by default!
            timeout_ms=timeout_ms,
        )
        if run_err:
            raise ValueError(run_err)

        s.capture_meta = meta or {}
        s.loaded = True

        # Summarize diagnostics without dumping thousands of elements
        elem_count = 0
        truncated = False
        if s.ours_diag_path.exists():
            diag = json.loads(s.ours_diag_path.read_text(encoding="utf-8"))
            elem_count = diag.get("total_elements", len(diag.get("elements") or []))
            truncated = bool(diag.get("truncated", False))

        console_entries = self._read_console_entries(limit=15)
        console_errors = [
            c for c in console_entries if str(c.get("level", "")).lower() in ("error", "exception") or c.get("kind") in ("exception", "rejection")
        ]

        return {
            "loaded": True,
            "target": display,
            "target_kind": kind,
            "viewport": {"width": width, "height": height, "scale": scale},
            "javascript_enabled": javascript,
            "js_engine": "Striped Gorilla",
            "element_count": elem_count,
            "diagnostics_truncated": truncated,
            "elapsed_ms": s.capture_meta.get("elapsed_ms"),
            "layout_stats": s.capture_meta.get("layout_stats"),
            "script_stats": s.capture_meta.get("script_stats"),
            "event_summary": s.capture_meta.get("event_summary"),
            "console_error_count": len(console_errors),
            "console_errors_preview": console_errors[:5],
            "page_report_summary": self._read_report_summary(),
            "next_steps": (
                "Call hiwave_compare_chrome() to pinpoint DOM/STYLE/GEOMETRY divergences against Chrome "
                "without screenshots, or hiwave_inspect_element / hiwave_style_cascade / hiwave_display_list to drill in."
            ),
        }

    def tool_compare_chrome(self, args: Dict[str, Any]) -> Dict[str, Any]:
        # Allow comparing either an explicit target OR the currently open session
        has_explicit_target = any(args.get(k) is not None for k in ("url", "path", "html"))
        if has_explicit_target:
            url, html_path, kind, display, err = self._resolve_target_args(args)
            if err:
                raise ValueError(err)
            width = int(args.get("width", 1280))
            height = int(args.get("height", 800))
            scale = float(args.get("scale", 1.0))
            javascript = bool(args.get("javascript", kind == "url"))
            live_ms = args.get("live_ms")
            live_ms = int(live_ms) if live_ms is not None else None
            shield = bool(args.get("shield", False))
            animations = bool(args.get("animations", False))
        else:
            if not self.session.loaded:
                raise ValueError("No page loaded — pass `url`, `path`, or `html` to hiwave_compare_chrome, or call hiwave_open first.")
            url = self.session.url
            html_path = self.session.html_path
            kind = self.session.target_kind or "file"
            display = self.session.target_display or ""
            width = int(args.get("width", self.session.width))
            height = int(args.get("height", self.session.height))
            scale = float(args.get("scale", self.session.scale))
            javascript = bool(args.get("javascript", self.session.javascript))
            live_ms = int(args["live_ms"]) if args.get("live_ms") is not None else self.session.live_ms
            shield = bool(args.get("shield", self.session.shield))
            animations = bool(args.get("animations", self.session.animations))

        threshold_px = float(args.get("threshold_px", 2.0))
        text_tolerance = int(args.get("text_tolerance", 2))
        include_head = bool(args.get("include_head", False))
        settle_ms = int(args.get("settle_ms", 1500 if kind == "url" else 50))
        max_roots = int(args.get("max_roots", 15))
        enrich_cascade = bool(args.get("enrich_cascade", True))
        include_overlay = bool(args.get("include_overlay", False))
        overlay_path_arg = args.get("overlay_path")
        timeout_ms = int(args.get("timeout_ms", 30000))

        s = self.session
        need_hiwave_run = (
            has_explicit_target
            or not s.ours_diag_path.exists()
            or width != s.width
            or height != s.height
            or scale != s.scale
            or (include_overlay and not s.frame_ppm_path.exists())
        )

        if need_hiwave_run:
            s.clear_stale_outputs()
            s.target_kind = kind
            s.target_display = display
            s.url = url
            s.html_path = html_path
            s.width = width
            s.height = height
            s.scale = scale
            s.javascript = javascript
            s.live_ms = live_ms
            s.shield = shield
            s.animations = animations

        chrome_target = url if url else str(html_path)
        assert chrome_target

        # Run HiWave and Chrome in parallel for minimum latency!
        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            f_hiwave = (
                pool.submit(
                    self._run_parity_capture,
                    url=url,
                    html_file=html_path,
                    width=width,
                    height=height,
                    scale=scale,
                    javascript=javascript,
                    live_ms=live_ms,
                    shield=shield,
                    animations=animations,
                    dump_frame=include_overlay,
                    timeout_ms=timeout_ms,
                )
                if need_hiwave_run
                else None
            )
            f_chrome = pool.submit(
                self._run_chrome_records,
                chrome_target,
                s.chrome_diag_path,
                width=width,
                height=height,
                scale=scale,
                settle_ms=settle_ms,
            )

            if f_hiwave is not None:
                hw_meta, hw_err = f_hiwave.result()
                if hw_err:
                    raise ValueError(hw_err)
                s.capture_meta = hw_meta or {}
                s.loaded = True

            ch_meta, ch_err = f_chrome.result()
            if ch_err:
                raise ValueError(ch_err)

        ours_doc = json.loads(s.ours_diag_path.read_text(encoding="utf-8"))
        chrome_doc = json.loads(s.chrome_diag_path.read_text(encoding="utf-8"))

        insp = self._load_inspector_diff()
        diff_result = insp.compare(ours_doc, chrome_doc, threshold_px, text_tolerance, include_head)
        s.last_diff = diff_result
        s.diff_path.write_text(json.dumps(diff_result, indent=2, sort_keys=True), encoding="utf-8")

        text_report = insp.format_report(diff_result)

        # Optional: enrich top STYLE roots with RustKit cascade provenance (winning + overridden rules!)
        cascade_hints: List[Dict[str, Any]] = []
        if enrich_cascade and html_path is not None and find_hiwave_mcp_bin(self.repo):
            style_roots = [r for r in (diff_result.get("roots") or []) if r.get("stage") == "STYLE"][:4]
            if style_roots:
                ok_sync, _ = self.mcp_bridge.sync_html_file(html_path, width, height)
                if ok_sync:
                    seen_sels = set()
                    for r in style_roots:
                        simple = extract_simple_selector(r.get("oracle_key") or r.get("selector") or "")
                        if not simple or simple in seen_sels:
                            continue
                        seen_sels.add(simple)
                        divergent_props = {f["property"] for f in r.get("fields") or [] if "property" in f}
                        st, st_err = self.mcp_bridge.call_tool("hiwave_style", {"selector": simple})
                        if not st_err and isinstance(st, dict) and st.get("elements"):
                            el0 = st["elements"][0]
                            declared = [
                                d
                                for d in (el0.get("declared") or [])
                                if d.get("property") in divergent_props
                            ]
                            cascade_hints.append(
                                {
                                    "root_selector": r.get("selector"),
                                    "queried_simple_selector": simple,
                                    "matched_elements": st.get("count"),
                                    "divergent_properties_cascade": declared,
                                }
                            )

        # Optional single annotated overlay PNG (ONLY if explicitly requested)
        overlay_info = None
        if include_overlay:
            out_overlay = (
                Path(str(overlay_path_arg)).expanduser()
                if overlay_path_arg
                else (self.scratch / "chrome_vs_hiwave_overlay.png")
            )
            frame_arg = str(s.frame_ppm_path) if s.frame_ppm_path.exists() else None
            drawn = insp.draw_overlay(diff_result, str(out_overlay), frame_arg, (width, height))
            overlay_info = {"path": str(out_overlay), "geometry_roots_drawn": drawn, "legend": "red=HiWave, blue=Chrome"}

        stage_counts = diff_result["summary"]["stage_counts"]
        total_roots = diff_result["summary"]["roots"]
        if total_roots == 0:
            next_step = (
                "DOM, STYLE, and GEOMETRY all agree with Chrome within threshold. "
                "If a visual bug still exists, it is in PAINT/RASTERIZATION: inspect "
                "`hiwave_display_list` first, or take one opt-in `hiwave_screenshot(compare_chrome=true)`."
            )
        elif stage_counts.get("DOM", 0) > 0:
            next_step = (
                "Start at DOM roots (`first_innermost`). Check `hiwave_console` for Striped Gorilla JS "
                "exceptions or missing Web APIs that prevented DOM mutations, or check HTML parsing."
            )
        elif stage_counts.get("STYLE", 0) > 0:
            next_step = (
                "Start at STYLE roots (`first_innermost`). Use `hiwave_style_cascade` (or `cascade_hints` "
                "below) to see which CSS rule won vs lost in RustKit."
            )
        else:
            next_step = (
                "DOM and STYLE agree — divergence enters at GEOMETRY (layout). Inspect `first_innermost` "
                "with `hiwave_inspect_element` and `hiwave_layout_tree`."
            )

        console_entries = self._read_console_entries(limit=15)
        console_errors = [
            c for c in console_entries if str(c.get("level", "")).lower() in ("error", "exception") or c.get("kind") in ("exception", "rejection")
        ]

        return {
            "target": display,
            "viewport": [width, height],
            "engines": {
                "hiwave": diff_result["page"].get("ours_engine"),
                "chrome": diff_result["page"].get("chrome_engine"),
                "pinned_chrome": (ch_meta or {}).get("pinned_chrome_used"),
                "js_engine": "Striped Gorilla",
                "javascript_enabled": javascript,
            },
            "text_summary": text_report,
            "matching": diff_result["matching"],
            "summary": diff_result["summary"],
            "first": diff_result["first"],
            "first_innermost": diff_result["first_innermost"],
            "roots": (diff_result.get("roots") or [])[:max_roots],
            "cascade_hints": cascade_hints,
            "striped_gorilla": {
                "script_stats": s.capture_meta.get("script_stats"),
                "console_error_count": len(console_errors),
                "console_errors": console_errors[:5],
                "event_summary": s.capture_meta.get("event_summary"),
            },
            "overlay": overlay_info,
            "next_step": next_step,
        }

    def tool_inspect_element(self, args: Dict[str, Any]) -> Dict[str, Any]:
        s = self.session
        if not s.loaded or not s.ours_diag_path.exists():
            raise ValueError("No page loaded — call hiwave_open or hiwave_compare_chrome first.")

        selector = args.get("selector")
        x = args.get("x")
        y = args.get("y")
        if selector is None and (x is None or y is None):
            raise ValueError("provide either `selector` or both `x` and `y` viewport coordinates")

        ours_doc = json.loads(s.ours_diag_path.read_text(encoding="utf-8"))
        elements = ours_doc.get("elements") or []
        matched: Optional[Dict[str, Any]] = None

        if selector is not None:
            sel = str(selector).strip()
            # 1. Exact match on oracle_key, structural selector, or #id
            for el in elements:
                ident = el.get("identity") or {}
                if sel in (ident.get("oracle_key"), ident.get("selector")):
                    matched = el
                    break
                if sel.startswith("#") and ident.get("id") == sel[1:]:
                    matched = el
                    break
            # 2. Simple .class or tag.class or tag match
            if matched is None:
                for el in elements:
                    ident = el.get("identity") or {}
                    tag = ident.get("tag", "")
                    classes = ident.get("classes") or []
                    if sel.startswith(".") and sel[1:] in classes:
                        matched = el
                        break
                    if "." in sel:
                        t_part, c_part = sel.split(".", 1)
                        if tag == t_part and c_part in classes:
                            matched = el
                            break
                    if tag == sel:
                        matched = el
                        break
            # 3. Substring fallback on oracle_key / selector
            if matched is None:
                for el in elements:
                    ident = el.get("identity") or {}
                    if sel in str(ident.get("oracle_key") or "") or sel in str(ident.get("selector") or ""):
                        matched = el
                        break
        else:
            px, py = float(x), float(y)
            # Find deepest element whose border_box contains (px, py)
            candidates = []
            for idx, el in enumerate(elements):
                bb = (el.get("box") or {}).get("border_box")
                if not bb:
                    continue
                bx, by, bw, bh = float(bb["x"]), float(bb["y"]), float(bb["w"]), float(bb["h"])
                if bx <= px <= bx + bw and by <= py <= by + bh and bw > 0 and bh > 0:
                    candidates.append((bw * bh, -idx, el))
            if candidates:
                # Smallest enclosing box (preferring later in tree order on ties)
                candidates.sort(key=lambda item: (item[0], item[1]))
                matched = candidates[0][2]

        if matched is None:
            raise ValueError(
                f"No element matched selector={selector!r} point=({x},{y}) among {len(elements)} elements."
            )

        result: Dict[str, Any] = {"hiwave": matched}

        # Attach Chrome comparison data for this element if available!
        if s.chrome_diag_path.exists():
            chrome_doc = json.loads(s.chrome_diag_path.read_text(encoding="utf-8"))
            ident = matched.get("identity") or {}
            our_id = ident.get("id")
            our_ok = ident.get("oracle_key")
            our_sel = ident.get("selector")
            insp = self._load_inspector_diff()
            our_norm = insp.normalize_key(our_ok or our_sel or "")
            chrome_match = None
            for cel in chrome_doc.get("elements") or []:
                cident = cel.get("identity") or {}
                if our_id and cident.get("id") == our_id:
                    chrome_match = cel
                    break
                cnorm = insp.normalize_key(cident.get("oracle_key") or cident.get("selector") or "")
                if our_norm and cnorm == our_norm:
                    chrome_match = cel
                    break
            if chrome_match:
                # Compute compact style & box diff between the two records
                style_diffs = {}
                os_map = matched.get("style") or {}
                cs_map = chrome_match.get("style") or {}
                for k in sorted(set(os_map) | set(cs_map)):
                    ov, cv = os_map.get(k), cs_map.get(k)
                    if ov is not None and cv is not None and ov != cv:
                        style_diffs[k] = {"hiwave": ov, "chrome": cv}
                ob = (matched.get("box") or {}).get("border_box")
                cb = (chrome_match.get("box") or {}).get("border_box")
                box_delta = None
                if ob and cb:
                    box_delta = {
                        "dx": round(ob["x"] - cb["x"], 2),
                        "dy": round(ob["y"] - cb["y"], 2),
                        "dw": round(ob["w"] - cb["w"], 2),
                        "dh": round(ob["h"] - cb["h"], 2),
                    }
                result["chrome_comparison"] = {
                    "matched_chrome_selector": (chrome_match.get("identity") or {}).get("selector"),
                    "chrome_border_box": cb,
                    "border_box_delta_hiwave_minus_chrome": box_delta,
                    "differing_computed_styles": style_diffs,
                }

        return result

    def tool_style_cascade(self, args: Dict[str, Any]) -> Dict[str, Any]:
        selector = args.get("selector")
        if not selector:
            raise ValueError("`selector` is required (simple selector: `tag`, `.class`, `#id`, or `tag.class`)")
        properties = args.get("properties")
        s = self.session
        if not s.loaded:
            raise ValueError("No page loaded — call hiwave_open or hiwave_compare_chrome first.")
        if s.html_path is None:
            raise ValueError(
                "hiwave_style_cascade uses the in-process `hiwave-mcp` cascade recorder, which currently "
                "operates on local HTML files or inline HTML (`path` / `html`). For a live URL, inspect "
                "computed styles via `hiwave_inspect_element` or save a local repro HTML first."
            )
        ok, err = self.mcp_bridge.sync_html_file(s.html_path, s.width, s.height)
        if not ok:
            raise ValueError(err or "failed to sync page with hiwave-mcp")
        res, err = self.mcp_bridge.call_tool("hiwave_style", {"selector": str(selector)})
        if err:
            raise ValueError(err)
        if properties and isinstance(res, dict) and isinstance(res.get("elements"), list):
            prop_set = {str(p).lower() for p in properties}
            for el in res["elements"]:
                if isinstance(el.get("computed"), dict):
                    el["computed"] = {k: v for k, v in el["computed"].items() if k.lower() in prop_set}
                if isinstance(el.get("declared"), list):
                    el["declared"] = [d for d in el["declared"] if str(d.get("property", "")).lower() in prop_set]
        return res

    def tool_layout_tree(self, args: Dict[str, Any]) -> Dict[str, Any]:
        s = self.session
        if not s.loaded or not s.layout_path.exists():
            raise ValueError("No page loaded — call hiwave_open or hiwave_compare_chrome first.")
        doc = json.loads(s.layout_path.read_text(encoding="utf-8"))
        root = doc.get("root") or doc
        filtered = filter_layout_tree(
            root,
            selector=args.get("selector"),
            tag=args.get("tag"),
            min_width=float(args["min_width"]) if args.get("min_width") is not None else None,
            min_height=float(args["min_height"]) if args.get("min_height") is not None else None,
            max_depth=int(args.get("max_depth", 4)),
            max_nodes=int(args.get("max_nodes", 80)),
        )
        return {
            "viewport": doc.get("viewport", {"width": s.width, "height": s.height}),
            **filtered,
        }

    def tool_display_list(self, args: Dict[str, Any]) -> Dict[str, Any]:
        s = self.session
        if not s.loaded or not s.display_list_path.exists():
            raise ValueError("No page loaded — call hiwave_open or hiwave_compare_chrome first.")
        doc = json.loads(s.display_list_path.read_text(encoding="utf-8"))
        commands = doc.get("commands") or []

        op_counts: Dict[str, int] = {}
        for c in commands:
            op = str(c.get("op", "unknown"))
            op_counts[op] = op_counts.get(op, 0) + 1

        op_filter = args.get("op")
        region = args.get("region")
        text_contains = args.get("text_contains")
        limit = int(args.get("limit", 60))
        offset = int(args.get("offset", 0))

        matched: List[Dict[str, Any]] = []
        for c in commands:
            if op_filter and c.get("op") != op_filter:
                continue
            if text_contains and text_contains.lower() not in str(c.get("text", "")).lower():
                continue
            if region:
                crect = command_rect(c)
                if crect is None or not rects_intersect(crect, region):
                    continue
            matched.append(c)

        page = matched[offset : offset + limit]
        return {
            "total_commands": len(commands),
            "op_counts": dict(sorted(op_counts.items())),
            "matched_commands": len(matched),
            "offset": offset,
            "returned": len(page),
            "commands": page,
        }

    def tool_page_report(self, _args: Dict[str, Any]) -> Dict[str, Any]:
        s = self.session
        if not s.loaded or not s.report_path.exists():
            raise ValueError("No page loaded — call hiwave_open or hiwave_compare_chrome first.")
        rep = json.loads(s.report_path.read_text(encoding="utf-8"))
        text = s.report_text_path.read_text(encoding="utf-8") if s.report_text_path.exists() else ""
        return {"text_report": text, "report": rep}

    def tool_console(self, args: Dict[str, Any]) -> Dict[str, Any]:
        s = self.session
        if not s.loaded:
            raise ValueError("No page loaded — call hiwave_open or hiwave_compare_chrome first.")
        level = args.get("level")
        limit = int(args.get("limit", 50))
        entries = self._read_console_entries(level=level, limit=limit)
        return {
            "js_engine": "Striped Gorilla",
            "javascript_enabled": s.javascript,
            "script_stats": s.capture_meta.get("script_stats"),
            "event_summary": s.capture_meta.get("event_summary"),
            "console_count": len(entries),
            "console": entries,
        }

    def tool_run_actions(self, args: Dict[str, Any]) -> Dict[str, Any]:
        s = self.session
        if not s.loaded:
            raise ValueError("No page loaded — call hiwave_open first.")
        actions = args.get("actions")
        if not isinstance(actions, list) or not actions:
            raise ValueError("`actions` must be a non-empty array of action objects (click, hover, key, scroll, resize, wait, live, eval)")
        timeout_ms = int(args.get("timeout_ms", 30000))

        # Accumulate actions or run fresh sequence
        replace = bool(args.get("replace_previous_actions", False))
        seq = list(actions) if replace else (list(s.actions or []) + list(actions))
        s.actions = seq
        s.javascript = True  # Actions run with Striped Gorilla enabled

        meta, err = self._run_parity_capture(
            url=s.url,
            html_file=s.html_path,
            width=s.width,
            height=s.height,
            scale=s.scale,
            javascript=True,
            live_ms=s.live_ms,
            shield=s.shield,
            animations=s.animations,
            actions=seq,
            dump_frame=False,
            timeout_ms=timeout_ms,
        )
        if err:
            raise ValueError(err)
        s.capture_meta = meta or {}
        s.last_diff = None

        return {
            "status": s.capture_meta.get("status"),
            "action_results": s.capture_meta.get("action_results"),
            "script_stats": s.capture_meta.get("script_stats"),
            "event_summary": s.capture_meta.get("event_summary"),
            "console_recent": self._read_console_entries(limit=15),
            "page_report_summary": self._read_report_summary(),
        }

    def tool_diff_case(self, args: Dict[str, Any]) -> Dict[str, Any]:
        case = args.get("case")
        reference = args.get("reference", "spec")
        stage = args.get("stage", "layout")
        if not case:
            raise ValueError("`case` is required (e.g. 'hero', 'important-width')")
        res, err = self.mcp_bridge.call_tool(
            "hiwave_diff",
            {"case": str(case), "reference": str(reference), "stage": str(stage)},
        )
        if err:
            raise ValueError(err)
        return res

    def tool_screenshot(self, args: Dict[str, Any]) -> Dict[str, Any]:
        s = self.session
        if not s.loaded:
            raise ValueError("No page loaded — call hiwave_open or hiwave_compare_chrome first.")

        # Capture frame on demand if we skipped it during screenshot-free open/compare
        if not s.frame_ppm_path.exists():
            meta, err = self._run_parity_capture(
                url=s.url,
                html_file=s.html_path,
                width=s.width,
                height=s.height,
                scale=s.scale,
                javascript=s.javascript,
                live_ms=s.live_ms,
                shield=s.shield,
                animations=s.animations,
                actions=s.actions,
                dump_frame=True,
            )
            if err:
                raise ValueError(err)
            if meta:
                s.capture_meta = meta

        out_path_arg = args.get("path")
        crop = args.get("crop")
        compare_chrome = bool(args.get("compare_chrome", False))
        include_overlay = bool(args.get("include_overlay", False))

        png_path = (
            Path(str(out_path_arg)).expanduser()
            if out_path_arg
            else (self.scratch / f"hiwave_{int(time.time())}.png")
        )
        info = convert_ppm_to_png(s.frame_ppm_path, png_path, crop=crop)
        result: Dict[str, Any] = {
            "hiwave_png": str(png_path),
            **info,
        }

        if compare_chrome:
            chrome_target = s.url if s.url else str(s.html_path)
            chrome_png = png_path.with_name(png_path.stem + "_chrome.png")
            ok, cerr = self._run_chrome_screenshot(chrome_target, chrome_png, s.width, s.height)
            if ok:
                sbs_png = png_path.with_name(png_path.stem + "_side_by_side.png")
                result["chrome_png"] = str(chrome_png)
                result["pixel_diff"] = compute_pixel_diff(png_path, chrome_png, diff_out=sbs_png)
            else:
                result["chrome_screenshot_error"] = cerr

        if include_overlay and s.last_diff is not None:
            insp = self._load_inspector_diff()
            ov_path = png_path.with_name(png_path.stem + "_overlay.png")
            drawn = insp.draw_overlay(s.last_diff, str(ov_path), str(s.frame_ppm_path), (s.width, s.height))
            result["overlay_png"] = str(ov_path)
            result["overlay_roots_drawn"] = drawn

        return result

    def tool_launch_app(self, args: Dict[str, Any]) -> Dict[str, Any]:
        app_bin = find_hiwave_app_bin(self.repo)
        if not app_bin:
            raise ValueError(
                f"HiWave GUI binary not found in {self.repo}/target/(release|debug)/hiwave or /Applications/HiWave.app."
            )
        url = args.get("url")
        if str(app_bin).endswith(".app/Contents/MacOS/hiwave") and shutil.which("open"):
            app_bundle = str(app_bin).split("/Contents/MacOS/")[0]
            cmd = ["open", "-a", app_bundle] + ([str(url)] if url else [])
            subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            return {"launched": app_bundle, "url": url, "mode": "macos-open"}

        cmd = [str(app_bin)] + ([str(url)] if url else [])
        proc = subprocess.Popen(cmd, cwd=str(self.repo), stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"launched": str(app_bin), "pid": proc.pid, "url": url, "mode": "direct"}

    def tool_build(self, args: Dict[str, Any]) -> Dict[str, Any]:
        cargo = find_cargo()
        if not cargo:
            raise ValueError("cargo executable not found in PATH or ~/.cargo/bin/cargo")
        targets = args.get("targets") or ["parity-capture", "hiwave-mcp"]
        profile = str(args.get("profile", "dev"))
        if profile not in ("dev", "parity", "release"):
            raise ValueError("`profile` must be one of `dev`, `parity`, or `release`")

        # Respect CLAUDE.md Mac load guard
        try:
            load1 = os.getloadavg()[0]
            if load1 > 10.0 and not args.get("force", False):
                raise ValueError(
                    f"1-minute load average is {load1:.2f} (> 10.0). Wait for heavy builds to finish or pass force=true."
                )
        except OSError:
            pass

        cmd = [cargo, "build"]
        if profile == "parity":
            cmd += ["--profile", "parity"]
        elif profile == "release":
            cmd.append("--release")
        for t in targets:
            if t not in ("parity-capture", "hiwave-mcp", "hiwave-app"):
                raise ValueError(f"unsupported build target: {t!r}")
            cmd += ["-p", t]

        t0 = time.monotonic()
        proc = subprocess.run(cmd, cwd=str(self.repo), capture_output=True, text=True, timeout=600)
        elapsed = round(time.monotonic() - t0, 2)

        # Recycle persistent daemon so fresh binary is picked up
        self.mcp_bridge.close()

        if proc.returncode != 0:
            raise ValueError(
                f"cargo build failed (exit {proc.returncode}, {elapsed}s):\n{proc.stderr[-1500:]}"
            )
        return {
            "built": targets,
            "profile": profile,
            "elapsed_s": elapsed,
            "binaries": {
                "parity_capture": str(find_parity_capture(self.repo)),
                "hiwave_mcp": str(find_hiwave_mcp_bin(self.repo)),
            },
        }

    # ---- Tool registry & dispatch -----------------------------------------

    def tool_definitions(self) -> List[Dict[str, Any]]:
        return [
            {
                "name": "hiwave_status",
                "description": (
                    "Check HiWave repo readiness: built RustKit/Striped-Gorilla binaries "
                    "(parity-capture, hiwave-mcp, hiwave app), pinned Chrome 148 oracle status, "
                    "and currently open page session."
                ),
                "inputSchema": {"type": "object", "properties": {}},
            },
            {
                "name": "hiwave_open",
                "description": (
                    "Open a URL, local HTML file, or inline HTML snippet in headless HiWave "
                    "(RustKit + Striped Gorilla JS). Captures full structured element diagnostics, "
                    "layout tree, paint display list, ranked page health report, and JS console/script "
                    "telemetry — with ZERO screenshots."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Live or local HTTP(S) URL to load"},
                        "path": {"type": "string", "description": "Path to a local HTML file (absolute or relative to hiwave-macos)"},
                        "html": {"type": "string", "description": "Inline HTML document string"},
                        "width": {"type": "integer", "description": "Viewport width in CSS px (default 1280)"},
                        "height": {"type": "integer", "description": "Viewport height in CSS px (default 800)"},
                        "scale": {"type": "number", "description": "Device scale factor (default 1.0)"},
                        "javascript": {"type": "boolean", "description": "Run Striped Gorilla JS (default true for URLs, false for static HTML fixtures)"},
                        "live_ms": {"type": "integer", "description": "Optional real-time live loop settle duration in ms (timers, RAF, observers)"},
                        "shield": {"type": "boolean", "description": "Enable HiWave ad/tracker shield"},
                        "animations": {"type": "boolean", "description": "Allow CSS animations/transitions to advance"},
                        "timeout_ms": {"type": "integer", "description": "Hard capture timeout in ms (default 30000)"},
                    },
                },
            },
            {
                "name": "hiwave_compare_chrome",
                "description": (
                    "Screenshot-free, stage-by-stage visual rendering comparison of HiWave "
                    "(RustKit + Striped Gorilla) vs pinned Chrome 148. Runs both engines in parallel "
                    "on the open page or a supplied url/path/html, matches every element, eliminates "
                    "cascading consequences, and returns the exact divergence stage (DOM -> STYLE -> "
                    "GEOMETRY -> PAINT), `first_innermost` root, top roots by affected area with exact "
                    "property/box deltas (dx/dy/dw/dh), Striped Gorilla JS errors, and automatic "
                    "RustKit CSS cascade provenance for STYLE roots. Produces ZERO screenshots unless "
                    "`include_overlay: true` is explicitly passed."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Optional URL (defaults to currently open page)"},
                        "path": {"type": "string", "description": "Optional local HTML file path"},
                        "html": {"type": "string", "description": "Optional inline HTML string"},
                        "width": {"type": "integer", "description": "Viewport width (default 1280 or session width)"},
                        "height": {"type": "integer", "description": "Viewport height (default 800 or session height)"},
                        "scale": {"type": "number", "description": "Device scale factor (default 1.0)"},
                        "javascript": {"type": "boolean", "description": "Run Striped Gorilla JS on HTML/file loads"},
                        "live_ms": {"type": "integer", "description": "Optional HiWave live loop duration in ms"},
                        "settle_ms": {"type": "integer", "description": "Chrome settle wait in ms (default 1500 for URLs, 50 for files)"},
                        "threshold_px": {"type": "number", "description": "Box delta threshold in px for GEOMETRY divergence (default 2.0)"},
                        "text_tolerance": {"type": "integer", "description": "Text-length tolerance for DOM divergence (default 2)"},
                        "include_head": {"type": "boolean", "description": "Also classify elements inside <head> (default false)"},
                        "max_roots": {"type": "integer", "description": "Max divergence roots to return (default 15)"},
                        "enrich_cascade": {"type": "boolean", "description": "Auto-attach RustKit winning/overridden CSS rules for top STYLE roots (default true)"},
                        "include_overlay": {"type": "boolean", "description": "Opt-in: render ONE red(HiWave)/blue(Chrome) box overlay PNG (default false)"},
                        "overlay_path": {"type": "string", "description": "Optional output path when include_overlay=true"},
                    },
                },
            },
            {
                "name": "hiwave_inspect_element",
                "description": (
                    "Inspect one element on the loaded HiWave page by CSS selector or viewport "
                    "coordinates (x, y). Returns identity, tree state, full computed styles, "
                    "border/padding/content boxes, paint/clip/opacity facts, AND direct side-by-side "
                    "Chrome style/box deltas if hiwave_compare_chrome was run."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "selector": {"type": "string", "description": "Selector, #id, .class, oracle_key, or structural selector"},
                        "x": {"type": "number", "description": "Viewport X in CSS px (alternative to selector)"},
                        "y": {"type": "number", "description": "Viewport Y in CSS px (alternative to selector)"},
                    },
                },
            },
            {
                "name": "hiwave_style_cascade",
                "description": (
                    "Ask RustKit's cascade recorder WHY an element got its computed style: returns "
                    "computed values plus per-property WINNING rule (selector, specificity, origin) "
                    "and EVERY OVERRIDDEN declaration. Essential for diagnosing 'parsed but dead' CSS "
                    "or !important/specificity bugs. Accepts simple selectors (`tag`, `.class`, `#id`, `tag.class`)."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "selector": {"type": "string", "description": "Simple selector, e.g. '.hero', '#nav', 'div.card'"},
                        "properties": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Optional list of CSS properties to filter output (keeps response tiny)",
                        },
                    },
                    "required": ["selector"],
                },
            },
            {
                "name": "hiwave_layout_tree",
                "description": (
                    "Inspect RustKit's computed layout tree with context-safe filtering by selector, "
                    "tag, minimum box size, depth, and node cap. Use after hiwave_compare_chrome "
                    "flags a GEOMETRY root."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "selector": {"type": "string", "description": "Substring/selector filter"},
                        "tag": {"type": "string", "description": "HTML tag filter (e.g. 'div', 'img')"},
                        "min_width": {"type": "number", "description": "Minimum border-box width in px"},
                        "min_height": {"type": "number", "description": "Minimum border-box height in px"},
                        "max_depth": {"type": "integer", "description": "Max tree depth when unfiltered (default 4)"},
                        "max_nodes": {"type": "integer", "description": "Max nodes returned (default 80)"},
                    },
                },
            },
            {
                "name": "hiwave_display_list",
                "description": (
                    "Inspect RustKit's flat, ordered paint command list (display list) with filtering "
                    "by op (`text`, `solid_color`, `linear_gradient`, `image`, etc.), viewport region "
                    "intersection, or text content. Separates layout bugs from paint/glyph-advance bugs "
                    "without taking screenshots."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "op": {"type": "string", "description": "Filter by paint op name (e.g. 'text', 'solid_color', 'image')"},
                        "text_contains": {"type": "string", "description": "Case-insensitive substring match on text commands"},
                        "region": {
                            "type": "object",
                            "description": "Filter to commands intersecting this CSS px rect",
                            "properties": {
                                "x": {"type": "number"},
                                "y": {"type": "number"},
                                "width": {"type": "number"},
                                "height": {"type": "number"},
                            },
                            "required": ["x", "y", "width", "height"],
                        },
                        "limit": {"type": "integer", "description": "Max commands returned (default 60)"},
                        "offset": {"type": "integer", "description": "Pagination offset (default 0)"},
                    },
                },
            },
            {
                "name": "hiwave_page_report",
                "description": (
                    "Return HiWave's deterministic `hiwave-page-report/1` diagnosis: root overflow/position, "
                    "covering overlays (>=30% viewport), viewport-band text/image/empty-painted/overlap/overflow "
                    "counts, and ranked 'most likely cause' findings."
                ),
                "inputSchema": {"type": "object", "properties": {}},
            },
            {
                "name": "hiwave_console",
                "description": (
                    "Inspect Striped Gorilla JavaScript execution telemetry for the open page: "
                    "console.log/warn/error entries, uncaught exceptions, unhandled rejections, "
                    "script stats, unsupported Web API counts, and failed network requests."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "level": {"type": "string", "description": "Optional level filter ('error', 'warn', 'log', 'info')"},
                        "limit": {"type": "integer", "description": "Max recent entries (default 50)"},
                    },
                },
            },
            {
                "name": "hiwave_run_actions",
                "description": (
                    "Interact with the loaded HiWave page using Striped Gorilla JS + input events "
                    "(`click`, `hover`, `key`, `scroll`, `resize`, `wait`, `live`, `eval`) and refresh "
                    "all structured diagnostics, layout, display list, and console state."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "actions": {
                            "type": "array",
                            "description": (
                                "Action steps, e.g. [{\"type\":\"click\",\"selector\":\"#btn\"}, "
                                "{\"type\":\"eval\",\"text\":\"document.title\"}, "
                                "{\"type\":\"scroll\",\"delta_y\":400}, {\"type\":\"live\",\"ms\":300}]"
                            ),
                            "items": {
                                "type": "object",
                                "properties": {
                                    "type": {"type": "string", "enum": ["wait", "click", "hover", "key", "resize", "scroll", "eval", "live"]},
                                    "selector": {"type": "string"},
                                    "x": {"type": "number"},
                                    "y": {"type": "number"},
                                    "text": {"type": "string"},
                                    "key": {"type": "string"},
                                    "modifiers": {"type": "array", "items": {"type": "string"}},
                                    "width": {"type": "integer"},
                                    "height": {"type": "integer"},
                                    "delta_x": {"type": "number"},
                                    "delta_y": {"type": "number"},
                                    "ms": {"type": "integer"},
                                },
                                "required": ["type"],
                            },
                        },
                        "replace_previous_actions": {"type": "boolean", "description": "Start from clean page load instead of appending to prior actions (default false)"},
                        "timeout_ms": {"type": "integer", "description": "Timeout in ms (default 30000)"},
                    },
                    "required": ["actions"],
                },
            },
            {
                "name": "hiwave_diff_case",
                "description": (
                    "Run deterministic stage diff (`layout` or `display_list`) against a committed "
                    "specification case under `crates/hiwave-mcp/cases/` (e.g. `hero`, `important-width`)."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "case": {"type": "string", "description": "Case name under crates/hiwave-mcp/cases/"},
                        "reference": {"type": "string", "description": "Reference name (default 'spec')"},
                        "stage": {"type": "string", "enum": ["layout", "display_list"], "description": "Stage to diff (default 'layout')"},
                    },
                    "required": ["case"],
                },
            },
            {
                "name": "hiwave_screenshot",
                "description": (
                    "Opt-in visual verification ONLY when structured introspection (hiwave_compare_chrome, "
                    "hiwave_display_list) indicates a paint/rasterization issue or the user explicitly asks "
                    "for an image. Saves a clean PNG (optionally cropped to a region), and can optionally "
                    "capture Chrome's PNG to compute pixel-diff % and a side-by-side comparison image."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "path": {"type": "string", "description": "Optional output PNG path"},
                        "crop": {
                            "type": "object",
                            "description": "Optional crop rect {x, y, width, height} to inspect only the affected region",
                            "properties": {
                                "x": {"type": "integer"},
                                "y": {"type": "integer"},
                                "width": {"type": "integer"},
                                "height": {"type": "integer"},
                            },
                            "required": ["x", "y", "width", "height"],
                        },
                        "compare_chrome": {"type": "boolean", "description": "Also capture Chrome PNG, compute pixel diff %, and save a 3-panel side-by-side PNG"},
                        "include_overlay": {"type": "boolean", "description": "Also draw red(HiWave)/blue(Chrome) box overlay from the latest comparison"},
                    },
                },
            },
            {
                "name": "hiwave_launch_app",
                "description": (
                    "Launch the visible macOS HiWave desktop browser application (optional URL) "
                    "when human visual inspection or interactive desktop testing is requested."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "url": {"type": "string", "description": "Optional URL to open in HiWave"},
                    },
                },
            },
            {
                "name": "hiwave_build",
                "description": (
                    "Rebuild HiWave's headless binaries (`parity-capture`, `hiwave-mcp`) after "
                    "editing RustKit or Striped Gorilla source code, and recycle the persistent "
                    "engine session."
                ),
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "targets": {
                            "type": "array",
                            "items": {"type": "string", "enum": ["parity-capture", "hiwave-mcp", "hiwave-app"]},
                            "description": "Crates to build (default ['parity-capture', 'hiwave-mcp'])",
                        },
                        "profile": {
                            "type": "string",
                            "enum": ["dev", "parity", "release"],
                            "description": "Cargo profile (default 'dev'; use 'parity' for fast opt-level 3 measurement builds)",
                        },
                        "force": {"type": "boolean", "description": "Override 1-min CPU load average > 10 guard"},
                    },
                },
            },
        ]

    def call_tool(self, name: str, args: Dict[str, Any]) -> Any:
        dispatch = {
            "hiwave_status": self.tool_status,
            "hiwave_open": self.tool_open,
            "hiwave_compare_chrome": self.tool_compare_chrome,
            "hiwave_inspect_element": self.tool_inspect_element,
            "hiwave_style_cascade": self.tool_style_cascade,
            "hiwave_layout_tree": self.tool_layout_tree,
            "hiwave_display_list": self.tool_display_list,
            "hiwave_page_report": self.tool_page_report,
            "hiwave_console": self.tool_console,
            "hiwave_run_actions": self.tool_run_actions,
            "hiwave_diff_case": self.tool_diff_case,
            "hiwave_screenshot": self.tool_screenshot,
            "hiwave_launch_app": self.tool_launch_app,
            "hiwave_build": self.tool_build,
        }
        fn = dispatch.get(name)
        if fn is None:
            raise ValueError(f"Unknown tool: {name}")
        return fn(args or {})

    def handle_request(self, req: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        method = req.get("method", "")
        req_id = req.get("id")
        params = req.get("params") or {}

        # Notifications carry no id and must not be answered
        if req_id is None and method.startswith("notifications/"):
            return None

        if method == "initialize":
            client_proto = params.get("protocolVersion", DEFAULT_PROTOCOL)
            negotiated = client_proto if client_proto in SUPPORTED_PROTOCOLS else DEFAULT_PROTOCOL
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "protocolVersion": negotiated,
                    "capabilities": {"tools": {"listChanged": False}},
                    "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
                    "instructions": (
                        "HiWave DevTools MCP: compare HiWave (RustKit + Striped Gorilla) against Chrome "
                        "using structured DOM/STYLE/GEOMETRY/PAINT introspection without excessive screenshots. "
                        "Start with `hiwave_compare_chrome` or `hiwave_open`, then drill down with "
                        "`hiwave_inspect_element`, `hiwave_style_cascade`, `hiwave_layout_tree`, "
                        "`hiwave_display_list`, and `hiwave_console` before taking any screenshot."
                    ),
                },
            }

        if method == "ping":
            return {"jsonrpc": "2.0", "id": req_id, "result": {}}

        if method == "tools/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": self.tool_definitions()}}

        if method == "resources/list":
            return {"jsonrpc": "2.0", "id": req_id, "result": {"resources": []}}

        if method == "prompts/list":
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "prompts": [
                        {
                            "name": "compare-rendering",
                            "description": "Compare a URL or HTML fixture in HiWave vs Chrome and pinpoint the first rendering divergence without excessive screenshots.",
                            "arguments": [
                                {"name": "target", "description": "URL or path to HTML fixture", "required": True}
                            ],
                        }
                    ]
                },
            }

        if method == "prompts/get":
            name = params.get("name")
            target = (params.get("arguments") or {}).get("target", "<target>")
            if name == "compare-rendering":
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "description": "Screenshot-free HiWave vs Chrome visual rendering comparison",
                        "messages": [
                            {
                                "role": "user",
                                "content": {
                                    "type": "text",
                                    "text": (
                                        f"Compare HiWave (RustKit + Striped Gorilla) vs Chrome on {target} "
                                        "using `hiwave_compare_chrome`. Identify the first innermost divergence "
                                        "root and stage (DOM, STYLE, GEOMETRY, or PAINT), drill in with "
                                        "`hiwave_inspect_element`, `hiwave_style_cascade`, `hiwave_display_list`, "
                                        "or `hiwave_console`, and only use `hiwave_screenshot` if DOM/STYLE/GEOMETRY "
                                        "agree and paint/rasterization must be verified."
                                    ),
                                },
                            }
                        ],
                    },
                }
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32602, "message": f"Unknown prompt: {name}"}}

        if method == "tools/call":
            name = params.get("name", "")
            arguments = params.get("arguments") or {}
            try:
                outcome = self.call_tool(name, arguments)
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": json.dumps(outcome, indent=2)}],
                        "isError": False,
                    },
                }
            except Exception as e:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "result": {
                        "content": [{"type": "text", "text": f"Error in {name}: {e}"}],
                        "isError": True,
                    },
                }

        if req_id is None:
            return None
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "error": {"code": -32601, "message": f"Method not found: {method}"},
        }

    def serve_forever(self) -> None:
        log(f"Started {SERVER_NAME} v{SERVER_VERSION} (repo={self.repo})")
        for raw_line in sys.stdin:
            line = raw_line.strip()
            if not line:
                continue
            try:
                req = json.loads(line)
            except json.JSONDecodeError as e:
                log(f"Ignoring invalid JSON line: {e}")
                continue
            if not isinstance(req, dict):
                continue
            resp = self.handle_request(req)
            if resp is not None:
                sys.stdout.write(json.dumps(resp, separators=(",", ":")) + "\n")
                sys.stdout.flush()


def main() -> int:
    server = HiwaveDevtoolsServer()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server._cleanup()
    return 0


if __name__ == "__main__":
    sys.exit(main())
