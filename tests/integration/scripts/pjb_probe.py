"""Live-server functional probe entry point.

This script is copied into the Paper server's ``plugins/PyJavaBridge/scripts``
directory. It exposes one harness command, ``/pjbprobe <case> <requestId>``,
which runs a registered functional case through the public PyJavaBridge Python
API and writes raw observations as JSON. Assertions are made by the Node test
harness against independent oracles (Mineflayer, files on disk, constants).
"""

from __future__ import annotations

import json
import os
import re
import traceback
from typing import Any, Dict

from bridge import *  # noqa: F401,F403

from pjb_cases import commands, containers, entities_effects, extensions_core, extensions_display, extensions_gameplay, extensions_world, furnaces, persistence, player_items, raycast, registry, scoreboards, server_world, signs, world_blocks  # noqa: F401

DATA_DIR = os.environ.get("PJB_DATA_DIR", os.path.join(os.getcwd(), "plugins", "PyJavaBridge"))
REQUEST_DIR = os.path.join(DATA_DIR, "test-requests")
RESULT_DIR = os.path.join(DATA_DIR, "test-results")
READY_FILE = os.path.join(DATA_DIR, ".probe-ready")
INFO_FILE = os.path.join(DATA_DIR, ".probe-info.json")

_REQUEST_ID_RE = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")
_CASE_NAME_RE = re.compile(r"[A-Za-z0-9_]{1,64}\Z")


def _safe_probe_path(directory: str, name: str) -> str:
    """Resolve a validated probe filename directly under *directory*."""
    if not _REQUEST_ID_RE.fullmatch(name):
        raise ValueError(f"invalid probe request id: {name!r}")
    base = os.path.realpath(directory)
    target = os.path.realpath(os.path.join(base, f"{name}.json"))
    if os.path.dirname(target) != base:
        raise ValueError("probe path escaped its directory")
    return target


def _write_json(path: str, value: Any) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(value, handle, default=str)
    os.replace(tmp, path)


def _read_request(request: str) -> Dict[str, Any]:
    with open(_safe_probe_path(REQUEST_DIR, request), "r", encoding="utf-8") as handle:
        return json.load(handle)


@command("Run a PyJavaBridge functional probe", name="pjbprobe")
async def pjbprobe(event: Event, case: str, request: str) -> None:
    """Run one functional case and report its raw observations."""
    try:
        if not _CASE_NAME_RE.fullmatch(case or ""):
            raise ValueError(f"invalid probe case name: {case!r}")
        payload = _read_request(request)
        name = str(payload.get("case", case))
        if not _CASE_NAME_RE.fullmatch(name):
            raise ValueError(f"invalid probe case name: {name!r}")
        data = payload.get("data") or {}
        func = registry.CASES.get(name)
        if func is None:
            raise KeyError(f"unknown probe case: {name}")
        value = await func(event, data)
        result = {"ok": True, "case": name, "value": value}
    except Exception as exc:  # noqa: BLE001 - report every failure to the harness
        result = {
            "ok": False,
            "case": case,
            "error": f"{type(exc).__name__}: {exc}",
            "traceback": traceback.format_exc(),
        }
    try:
        result_path = _safe_probe_path(RESULT_DIR, request)
        _write_json(result_path, result)
    except Exception as exc:  # noqa: BLE001 - never write outside the result dir
        print(f"[PyJavaBridge] refusing to write probe result: {exc}")
    try:
        event.player.send_message(f"PJBIT:{request}:{'ok' if result['ok'] else 'fail'}")
    except Exception:
        print(f"PJBIT:{request}:fail")


@event(non_blocking=True)
async def player_chat(event: Event) -> None:
    """Independent chat handler: must run even if another script raises."""
    message = str(getattr(event, "message", ""))
    if message.startswith("PJB-CHAT:"):
        event.player.send_message("PROBE-CHAT-OK:" + message)


@event(non_blocking=True)
async def server_boot(event: Event) -> None:
    """Publish probe metadata once the bridge is ready."""
    _write_json(INFO_FILE, {
        "python": os.sys.version,
        "version": str(server.version),
        "cases": sorted(registry.CASES),
    })


_write_json(READY_FILE, {"ready": True, "cases": sorted(registry.CASES)})
