"""Unit tests for the built-in Model Context Protocol (MCP) stdio server."""

from __future__ import annotations

import io
import json

from ecverify.mcp_server import handle_mcp_request, serve_stdio


def test_mcp_initialize_and_list_tools() -> None:
    init_resp = handle_mcp_request({"jsonrpc": "2.0", "id": 1, "method": "initialize"})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "ecverify"

    # Notification returns None
    assert handle_mcp_request({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None

    tools_resp = handle_mcp_request({"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
    assert tools_resp is not None
    names = {t["name"] for t in tools_resp["result"]["tools"]}
    assert "verify_eurocode_member" in names
    assert "verify_eurocode_batch" in names


def test_mcp_stdio_tool_call() -> None:
    req = {
        "jsonrpc": "2.0",
        "id": 3,
        "method": "tools/call",
        "params": {
            "name": "verify_eurocode_member",
            "arguments": {
                "check": {
                    "type": "bolted_shear_connection",
                    "v_ed_kn": 200.0,
                    "n_bolts": 4,
                    "bolt_size": "M20",
                    "bolt_class": "8.8",
                    "t_plate_mm": 16.0,
                }
            },
        },
    }
    stdin = io.StringIO(json.dumps(req) + "\n")
    stdout = io.StringIO()
    assert serve_stdio(stdin=stdin, stdout=stdout) == 0
    resp = json.loads(stdout.getvalue().strip())
    assert resp["result"]["isError"] is False
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert payload["passed"] is True
    assert payload["standard"] == "EN 1993-1-8"
