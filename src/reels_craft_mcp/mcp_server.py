"""Pure-Python stdio MCP server for Reels Craft (AI workflows for ArtCraft)."""

from __future__ import annotations

import contextlib
import json
import os
import sys
import traceback
from typing import Any, Dict, Optional, Tuple

from reels_craft_mcp import __version__
from reels_craft_mcp.config import sync_migrated_env
from reels_craft_mcp.tools_catalog import TOOL_MAP, TOOLS

SERVER_INFO = {"name": "reels-craft", "version": __version__}
SUPPORTED_PROTOCOL = "2024-11-05"


def _read_message() -> Tuple[Optional[Dict[str, Any]], str]:
    while True:
        line = sys.stdin.buffer.readline()
        if not line:
            return None, "jsonl"
        text = line.decode("utf-8", errors="replace").strip()
        if not text:
            continue
        if text.lower().startswith("content-length:"):
            length = int(text.split(":", 1)[1].strip())
            while True:
                hdr = sys.stdin.buffer.readline()
                if not hdr or hdr in (b"\r\n", b"\n"):
                    break
            body = sys.stdin.buffer.read(length)
            return json.loads(body.decode("utf-8")), "lsp"
        return json.loads(text), "jsonl"


def _write_message(payload: Dict[str, Any], framing: str) -> None:
    raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    if framing == "lsp":
        header = f"Content-Length: {len(raw)}\r\n\r\n".encode("ascii")
        sys.stdout.buffer.write(header + raw)
    else:
        sys.stdout.buffer.write(raw + b"\n")
    sys.stdout.buffer.flush()


def _handle_request(msg: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    req_id = msg.get("id")
    method = str(msg.get("method") or "")
    params = msg.get("params") if isinstance(msg.get("params"), dict) else {}

    if method == "notifications/initialized" or req_id is None:
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "initialize":
        client_proto = str(params.get("protocolVersion") or SUPPORTED_PROTOCOL)
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": client_proto or SUPPORTED_PROTOCOL,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": SERVER_INFO,
            },
        }
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {"name": name, "description": desc, "inputSchema": schema}
                    for name, desc, schema, _ in TOOLS
                ]
            },
        }
    if method == "tools/call":
        name = str(params.get("name") or "")
        args = params.get("arguments") if isinstance(params.get("arguments"), dict) else {}
        fn = TOOL_MAP.get(name)
        if not fn:
            return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Unknown tool: {name}"}}
        try:
            with contextlib.redirect_stdout(sys.stderr):
                sync_migrated_env()
                result = fn(args)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False, indent=2)}],
                    "isError": False,
                },
            }
        except Exception as exc:
            traceback.print_exc(file=sys.stderr)
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False)}],
                    "isError": True,
                },
            }
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> None:
    os.environ.setdefault("PYTHONUNBUFFERED", "1")
    while True:
        try:
            msg, framing = _read_message()
        except Exception as exc:
            print(f"[reels-craft-mcp] Parse error: {exc}", file=sys.stderr)
            continue
        if msg is None:
            break
        resp = _handle_request(msg)
        if resp is not None:
            _write_message(resp, framing)


if __name__ == "__main__":
    main()
