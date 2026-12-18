"""Zero-dependency Model Context Protocol (MCP) stdio server for AI coding agents (Codex, etc.)."""

from __future__ import annotations

import json
import sys
from typing import Any, TextIO

from ecverify.batch import CHECK_TYPES, get_batch_json_schema, run_batch_spec
from ecverify.en1998 import elastic_response_spectrum

MCP_PROTOCOL_VERSION = "2024-11-05"

MCP_TOOLS: list[dict[str, Any]] = [
    {
        "name": "verify_eurocode_member",
        "description": (
            "Run a deterministic, clause-cited Eurocode structural or geotechnical verification "
            "(EN 1992 concrete/punching/column N-M, EN 1993 steel/buckling/LTB/connections, "
            "EN 1995 timber, EN 1997 shallow foundations) with National Annex presets."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["check"],
            "properties": {
                "check": {
                    "type": "object",
                    "description": (
                        f"Check parameters; 'type' must be one of: {', '.join(CHECK_TYPES)}"
                    ),
                    "required": ["type"],
                    "properties": {
                        "type": {"type": "string", "enum": list(CHECK_TYPES)},
                        "na": {"type": "string", "enum": ["EN", "UK", "DE", "FR", "IT"]},
                    },
                },
                "format": {"type": "string", "enum": ["json", "markdown"], "default": "json"},
            },
        },
    },
    {
        "name": "verify_eurocode_batch",
        "description": (
            "Execute a multi-member Eurocode project specification and return pass/fail "
            "utilization results plus an auditable Markdown or HTML5 calculation report."
        ),
        "inputSchema": get_batch_json_schema(),
    },
    {
        "name": "evaluate_en1998_spectrum",
        "description": (
            "Evaluate EN 1998-1 Type 1 or Type 2 horizontal elastic/design response spectrum."
        ),
        "inputSchema": {
            "type": "object",
            "required": ["t_s", "a_gr_ms2"],
            "properties": {
                "t_s": {"type": "number", "description": "Vibration period T [s]"},
                "a_gr_ms2": {"type": "number", "description": "Reference PGA a_gR [m/s^2]"},
                "ground_type": {
                    "type": "string",
                    "enum": ["A", "B", "C", "D", "E"],
                    "default": "C",
                },
                "spectrum_type": {"type": "integer", "enum": [1, 2], "default": 1},
                "behavior_factor_q": {"type": "number"},
            },
        },
    },
]


def handle_mcp_request(msg: dict[str, Any]) -> dict[str, Any] | None:
    """Process one JSON-RPC 2.0 MCP message and return a response (or None for notifications)."""
    method = msg.get("method", "")
    req_id = msg.get("id")

    # Notifications have no id
    if req_id is None:
        return None

    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {}},
                "serverInfo": {"name": "ecverify", "version": "0.5.0"},
            },
        }

    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}

    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": req_id, "result": {"tools": MCP_TOOLS}}

    if method == "tools/call":
        params = msg.get("params") or {}
        tool_name = params.get("name")
        args = params.get("arguments") or {}
        try:
            if tool_name == "verify_eurocode_member":
                chk = args.get("check") or {}
                rep = run_batch_spec({"checks": [chk], "national_annex": chk.get("na", "EN")})
                res = rep.results[0]
                text = (
                    res.to_markdown()
                    if args.get("format") == "markdown"
                    else json.dumps(res.to_dict(), indent=2)
                )
            elif tool_name == "verify_eurocode_batch":
                rep = run_batch_spec(args)
                payload = {
                    "all_passed": rep.all_passed,
                    "results": [r.to_dict() for r in rep.results],
                    "markdown": rep.to_markdown(),
                }
                text = json.dumps(payload, indent=2)
            elif tool_name == "evaluate_en1998_spectrum":
                gt = str(args.get("ground_type", "C"))
                st = int(args.get("spectrum_type", 1))
                pt = elastic_response_spectrum(
                    t_s=float(args["t_s"]),
                    a_gr_ms2=float(args["a_gr_ms2"]),
                    ground_type=gt,  # type: ignore[arg-type]
                    spectrum_type=st,  # type: ignore[arg-type]
                    behavior_factor_q=(
                        float(args["behavior_factor_q"]) if "behavior_factor_q" in args else None
                    ),
                )
                text = json.dumps(
                    {
                        "t_s": pt.t_s,
                        "se_ms2": round(pt.se_ms2, 6),
                        "sd_ms2": round(pt.sd_ms2, 6) if pt.sd_ms2 is not None else None,
                        "branch": pt.branch,
                    },
                    indent=2,
                )
            else:
                return {
                    "jsonrpc": "2.0",
                    "id": req_id,
                    "error": {"code": -32601, "message": f"Unknown tool '{tool_name}'"},
                }
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {"content": [{"type": "text", "text": text}], "isError": False},
            }
        except Exception as exc:
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "content": [{"type": "text", "text": f"Verification error: {exc}"}],
                    "isError": True,
                },
            }

    return {
        "jsonrpc": "2.0",
        "id": req_id,
        "error": {"code": -32601, "message": f"Method not found: {method}"},
    }


def serve_stdio(stdin: TextIO = sys.stdin, stdout: TextIO = sys.stdout) -> int:
    """Run the newline-delimited JSON-RPC 2.0 MCP server over stdio."""
    for raw_line in stdin:
        line = raw_line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            continue
        response = handle_mcp_request(msg)
        if response is not None:
            stdout.write(json.dumps(response) + "\n")
            stdout.flush()
    return 0
