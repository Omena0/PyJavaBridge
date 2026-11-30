"""Client Mod integration probe cases.

These cases run inside the Paper server's Python interpreter and use
``client_mod.session(player)`` to interact with a connected Fabric client
running the PJBClient mod.

Each case is registered with :func:`probe` and can be triggered via
``/pjbtest <caseName> <requestId>`` from an in-game player.

The harness connects a Fabric client with PJBClient, then runs each probe
case against that client. Results are written as JSON for the harness to assert.
"""

from __future__ import annotations

import asyncio
import json
import os
import traceback
from typing import Any, Awaitable, Callable, Dict

from bridge import *  # noqa: F401,F403
from bridge import _connection
from bridge.extensions.client_mod import client

DATA_DIR = os.environ.get("PJB_DATA_DIR", os.path.join(os.getcwd(), "plugins", "PyJavaBridge"))
RESULT_DIR = os.path.join(DATA_DIR, "test-results")
REQUEST_DIR = os.path.join(DATA_DIR, "test-requests")

CASES: Dict[str, Callable[[Any, Dict[str, Any]], Awaitable[Any]]] = {}


def probe(name: str) -> Callable:
    """Register a probe case."""
    def decorator(func: Callable) -> Callable:
        CASES[name] = func
        return func
    return decorator


def write_json(path: str, value: Any) -> None:
    """Atomically write JSON to *path*."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(value, handle, default=str)
    os.replace(tmp, path)


def read_json(path: str) -> Any:
    """Read JSON from *path*."""
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _session(p: Any) -> Any:
    """Get a client_mod session for a player."""
    return client.session(p)


def _ok(value: Any = None) -> Dict[str, Any]:
    return {"status": "ok", "value": value}


def _fail(code: str, message: str) -> Dict[str, Any]:
    return {"status": "fail", "code": code, "message": message}


# ---------------------------------------------------------------------------
# Connection / lifecycle
# ---------------------------------------------------------------------------

@probe("client_mod_available")
async def client_mod_available(event: Any, data: Dict[str, Any]) -> Any:
    """Verify the client_mod channel is available for the player."""
    p = event.player
    session = _session(p)
    available = await session.is_available()
    return {"available": bool(available)}


@probe("client_mod_capabilities")
async def client_mod_capabilities(event: Any, data: Dict[str, Any]) -> Any:
    """Query client capabilities via metrics command."""
    p = event.player
    session = _session(p)
    metrics = await session.metrics_get()
    return {"metrics": metrics}


@probe("client_mod_handshake")
async def client_mod_handshake(event: Any, data: Dict[str, Any]) -> Any:
    """Full handshake verification: available + permissions + metrics."""
    p = event.player
    session = _session(p)
    available = await session.is_available()
    perms = await session.get_permissions()
    metrics = await session.metrics_get()
    return {
        "available": bool(available),
        "permissions": perms,
        "metrics": metrics,
    }


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------

@probe("client_mod_command_raycast")
async def client_mod_command_raycast(event: Any, data: Dict[str, Any]) -> Any:
    """Test raycast command."""
    p = event.player
    session = _session(p)
    result = await session.raycast(max_distance=10.0, timeout_ms=5000)
    return {"raycast": result}


@probe("client_mod_command_entities_list")
async def client_mod_command_entities_list(event: Any, data: Dict[str, Any]) -> Any:
    """Test entities.list command."""
    p = event.player
    session = _session(p)
    result = await session.entities_list(timeout_ms=5000)
    return {"entities_list": result}


@probe("client_mod_command_entities_query")
async def client_mod_command_entities_query(event: Any, data: Dict[str, Any]) -> Any:
    """Test entities.query command."""
    p = event.player
    session = _session(p)
    result = await session.entities_query({"type": "player"}, timeout_ms=5000)
    return {"entities_query": result}


@probe("client_mod_command_particles")
async def client_mod_command_particles(event: Any, data: Dict[str, Any]) -> Any:
    """Test particles.spawn command."""
    p = event.player
    session = _session(p)
    result = await session.particles_spawn(
        particle="minecraft:smoke", count=1, timeout_ms=5000
    )
    return {"particles": result}


@probe("client_mod_command_metrics")
async def client_mod_command_metrics(event: Any, data: Dict[str, Any]) -> Any:
    """Test metrics.get command."""
    p = event.player
    session = _session(p)
    result = await session.metrics_get(timeout_ms=5000)
    return {"metrics": result}


@probe("client_mod_command_unknown_capability")
async def client_mod_command_unknown_capability(event: Any, data: Dict[str, Any]) -> Any:
    """Test calling an unknown capability returns an error."""
    p = event.player
    session = _session(p)
    result = await session.command("nonexistent.capability", {}, timeout_ms=3000)
    return {"unknown_capability": result}


# ---------------------------------------------------------------------------
# Permissions
# ---------------------------------------------------------------------------

@probe("client_mod_permissions_get")
async def client_mod_permissions_get(event: Any, data: Dict[str, Any]) -> Any:
    """Get current permissions for the player."""
    p = event.player
    session = _session(p)
    perms = await session.get_permissions()
    return {"permissions": perms}


@probe("client_mod_permissions_set")
async def client_mod_permissions_set(event: Any, data: Dict[str, Any]) -> Any:
    """Test granting and revoking a test capability."""
    p = event.player
    session = _session(p)

    before = await session.get_permissions()

    result = await session.set_permissions(
        ["client_mod.test_capability"],
        reason="integration test",
        remember_prompt=False,
        timeout_ms=10000,
    )

    after = await session.get_permissions()

    return {
        "before": before,
        "grant_result": result,
        "after": after,
        "granted": "client_mod.test_capability" in after,
    }


@probe("client_mod_permissions_revoke")
async def client_mod_permissions_revoke(event: Any, data: Dict[str, Any]) -> Any:
    """Test revoking all capabilities."""
    p = event.player
    session = _session(p)

    await session.set_permissions([], reason="revoke test", remember_prompt=False, timeout_ms=10000)
    after = await session.get_permissions()

    return {"after": after, "empty": len(after) == 0}


# ---------------------------------------------------------------------------
# Script registration (JavaScript)
# ---------------------------------------------------------------------------

@probe("client_mod_script_register_js")
async def client_mod_script_register_js(event: Any, data: Dict[str, Any]) -> Any:
    """Register and auto-start a JavaScript test script."""
    p = event.player
    session = _session(p)

    js_source = """
(function() {
    'use strict';
    pjb.log('JS test script running');
    return {
        status: 'ok',
        result: 42,
        message: 'Hello from JS sandbox'
    };
})();
"""

    result = await session.register_script(
        name="integration_test_js",
        source=js_source,
        auto_start=True,
        metadata={"test": True, "language": "js"},
        timeout_ms=5000,
    )

    return {"register_js": result}


@probe("client_mod_script_register_js_manual")
async def client_mod_script_register_js_manual(event: Any, data: Dict[str, Any]) -> Any:
    """Register a JS script without auto-start, then start it manually."""
    p = event.player
    session = _session(p)

    js_source = """
(function() {
    'use strict';
    pjb.log('Manual JS start');
    return { status: 'ok', manual: true };
})();
"""

    result = await session.register_script(
        name="integration_test_js_manual",
        source=js_source,
        auto_start=False,
        metadata={"test": True},
        timeout_ms=5000,
    )

    # Manually start via script.control.start
    start_result = await session.command("script.control.start", {"name": "integration_test_js_manual"}, timeout_ms=5000)

    return {"register_js": result, "start_manual": start_result}


@probe("client_mod_script_register_js_invalid")
async def client_mod_script_register_js_invalid(event: Any, data: Dict[str, Any]) -> Any:
    """Register a JS script with invalid source - should fail gracefully."""
    p = event.player
    session = _session(p)

    result = await session.register_script(
        name="integration_test_js_invalid",
        source="this is not valid javascript {{{",
        auto_start=True,
        metadata={"test": True},
        timeout_ms=5000,
    )

    return {"invalid_js": result}


# ---------------------------------------------------------------------------
# Script registration (WASM)
# ---------------------------------------------------------------------------

@probe("client_mod_script_register_wasm")
async def client_mod_script_register_wasm(event: Any, data: Dict[str, Any]) -> Any:
    """Register and run a WASM test module."""
    p = event.player
    session = _session(p)

    # Minimal WASM module that exports a function returning 42
    # (module (func (export "answer") (result i32) (i32.const 42)))
    wasm_b64 = "AGFzbQEAAAABBwFgAmYC"

    result = await session.register_script(
        name="integration_test_wasm",
        source=wasm_b64,
        auto_start=True,
        metadata={"type": "wasm", "test": True},
        timeout_ms=5000,
    )

    return {"register_wasm": result}


@probe("client_mod_script_register_wasm_invalid")
async def client_mod_script_register_wasm_invalid(event: Any, data: Dict[str, Any]) -> Any:
    """Register an invalid WASM module - should fail gracefully."""
    p = event.player
    session = _session(p)

    result = await session.register_script(
        name="integration_test_wasm_invalid",
        source="not valid base64 wasm!!!",
        auto_start=True,
        metadata={"type": "wasm", "test": True},
        timeout_ms=5000,
    )

    return {"invalid_wasm": result}


# ---------------------------------------------------------------------------
# Custom data
# ---------------------------------------------------------------------------

@probe("client_mod_custom_data_send")
async def client_mod_custom_data_send(event: Any, data: Dict[str, Any]) -> Any:
    """Test sending custom data over the client_mod channel."""
    p = event.player
    session = _session(p)

    payload = {
        "test_id": "integration_custom_data",
        "value": "hello",
        "number": 123,
        "nested": {"key": "value"},
        "array": [1, 2, 3],
    }

    result = await session.data(channel="test_channel", payload=payload, timeout_ms=5000)
    return {"custom_data": result}


@probe("client_mod_custom_data_request_key")
async def client_mod_custom_data_request_key(event: Any, data: Dict[str, Any]) -> Any:
    """Test request_key data lookup from server registry."""
    p = event.player
    session = _session(p)

    # Register request data on the server side first
    from bridge import _connection
    result = await _connection.call(
        target="client_mod",
        method="registerRequestData",
        args=[p, "test_request_key", {"server_value": "from_registry"}],
    )

    # Now the client can request this key
    data_result = await session.data(
        channel="request_key",
        payload={"request_key": "test_request_key"},
        timeout_ms=5000,
    )

    # Clean up
    await _connection.call(
        target="client_mod",
        method="unregisterRequestData",
        args=[p, "test_request_key"],
    )

    return {"register": result, "request_key_data": data_result}


# ---------------------------------------------------------------------------
# Client preferences
# ---------------------------------------------------------------------------

@probe("client_mod_client_pref_set_get")
async def client_mod_client_pref_set_get(event: Any, data: Dict[str, Any]) -> Any:
    """Test setting and getting client preferences."""
    p = event.player
    session = _session(p)

    set_result = await session.client_pref_set("test_key", "test_value", timeout_ms=5000)
    get_result = await session.client_pref_get("test_key", timeout_ms=5000)

    return {"set": set_result, "get": get_result}


# ---------------------------------------------------------------------------
# UI prompt
# ---------------------------------------------------------------------------

@probe("client_mod_ui_prompt_confirm")
async def client_mod_ui_prompt_confirm(event: Any, data: Dict[str, Any]) -> Any:
    """Test UI prompt confirmation."""
    p = event.player
    session = _session(p)

    result = await session.ui_prompt_confirm(
        title="Test Prompt",
        message="Do you accept?",
        remember_option=False,
        timeout_ms=5000,
    )

    return {"prompt": result}


# ---------------------------------------------------------------------------
# Script control
# ---------------------------------------------------------------------------

@probe("client_mod_script_control")
async def client_mod_script_control(event: Any, data: Dict[str, Any]) -> Any:
    """Test script start/stop/reload lifecycle."""
    p = event.player
    session = _session(p)

    js_source = """
(function() {
    'use strict';
    pjb.log('Lifecycle test script');
    return { status: 'ok', lifecycle: true };
})();
"""

    # Register
    reg = await session.register_script(
        name="integration_test_lifecycle",
        source=js_source,
        auto_start=False,
        metadata={"test": True},
        timeout_ms=5000,
    )

    # Start
    start = await session.command("script.control.start", {"name": "integration_test_lifecycle"}, timeout_ms=5000)

    # Stop
    stop = await session.command("script.control.stop", {"name": "integration_test_lifecycle"}, timeout_ms=5000)

    return {"register": reg, "start": start, "stop": stop}


# ---------------------------------------------------------------------------
# Audio stream
# ---------------------------------------------------------------------------

@probe("client_mod_audio_stream")
async def client_mod_audio_stream(event: Any, data: Dict[str, Any]) -> Any:
    """Test audio stream start/stop."""
    p = event.player
    session = _session(p)

    result = await session.command("audio.stream.start", {
        "sample_rate": 48000,
        "channels": 2,
    }, timeout_ms=5000)

    return {"audio_stream": result}


# ---------------------------------------------------------------------------
# Voice
# ---------------------------------------------------------------------------

@probe("client_mod_voice_subscribe")
async def client_mod_voice_subscribe(event: Any, data: Dict[str, Any]) -> Any:
    """Test voice subscribe/unsubscribe."""
    p = event.player
    session = _session(p)

    result = await session.command("voice.subscribe", {
        "stream_id": "test_voice_stream",
        "mix": False,
    }, timeout_ms=5000)

    return {"voice": result}


# ---------------------------------------------------------------------------
# Protocol robustness
# ---------------------------------------------------------------------------

@probe("client_mod_protocol_invalid_packet")
async def client_mod_protocol_invalid_packet(event: Any, data: Dict[str, Any]) -> Any:
    """The server should handle unknown packet types gracefully."""
    p = event.player
    session = _session(p)
    # This tests that calling with garbage doesn't crash the server
    try:
        result = await session.command("", {}, timeout_ms=1000)
        return {"empty_capability": result}
    except Exception as exc:
        return {"empty_capability_error": str(exc)}


@probe("client_mod_timeout")
async def client_mod_timeout(event: Any, data: Dict[str, Any]) -> Any:
    """Test that a request with very short timeout times out."""
    p = event.player
    session = _session(p)
    result = await session.command("metrics.get", {}, timeout_ms=1)
    return {"timeout_result": result}


# ---------------------------------------------------------------------------
# Server boot event - register case list
# ---------------------------------------------------------------------------

@event(non_blocking=True)
async def server_boot(event: Any) -> None:
    """Record client_mod probe case availability on server boot."""
    names = sorted(CASES)
    print(f"[client_mod_probe] {len(names)} cases registered: {','.join(names)}")
    # Register custom event handler for /pjbtest command
    _connection.on("pjbtest_case", pjbtest_case_handler)


async def execute_case(name: str, data: Dict[str, Any], event: Any) -> Any:
    """Run one probe case and return its serialized result."""
    case = CASES.get(name)
    if case is None:
        raise KeyError(f"Unknown probe case: {name}")
    return await case(event, data)


# ---------------------------------------------------------------------------
# PJBTest command handler - triggered by /pjbtest <caseName> <requestId>
# ---------------------------------------------------------------------------

async def pjbtest_case_handler(event: Any) -> None:
    """Handle /pjbtest command: execute a probe case and write result to JSON."""
    fields = event.fields if hasattr(event, 'fields') else {}
    case_name = fields.get("case")
    request_id = fields.get("requestId")
    player_name = fields.get("player")

    if not case_name or not request_id or not player_name:
        print(f"[client_mod_probe] Invalid pjbtest_case event: missing fields")
        return

    # Look up the player by name
    from bridge import server as _server
    player = _server.get_player(player_name) if hasattr(_server, 'get_player') else None
    if player is None:
        print(f"[client_mod_probe] Player not found: {player_name}")
        return

    # Create a minimal event object with the player
    class _FakeEvent:
        def __init__(self, p):
            self.player = p
            self.fields = {"player": p}

    fake_event = _FakeEvent(player)

    # Execute the probe case
    try:
        result = await execute_case(case_name, {}, fake_event)
        # Write result to JSON file
        result_dir = os.path.join(DATA_DIR, "test-results")
        os.makedirs(result_dir, exist_ok=True)
        result_file = os.path.join(result_dir, f"{case_name}-{request_id}.json")
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(result, f, default=str)
        print(f"[client_mod_probe] Test case '{case_name}' completed: {result_file}")
    except Exception as exc:
        print(f"[client_mod_probe] Test case '{case_name}' failed: {exc}")
        traceback.print_exc()
        # Write error result
        result_dir = os.path.join(DATA_DIR, "test-results")
        os.makedirs(result_dir, exist_ok=True)
        result_file = os.path.join(result_dir, f"{case_name}-{request_id}.json")
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump({"status": "error", "error": str(exc)}, f, default=str)
