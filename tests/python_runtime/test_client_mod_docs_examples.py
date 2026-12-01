"""Every ``python`` block in docs/src/client_mod/ must run against the typed API.

Blocks are wrapped in an async function so top-level ``await`` works. Free names
used by the examples (``player``, ``server``, ``source``, ...) are supplied as
fixtures. ``ffmpeg`` and file reads are stubbed so audio and script examples run
without a real server.
"""
from __future__ import annotations

import asyncio
import io
import pathlib
import re
import textwrap
import unittest
from typing import Any
from unittest import mock

from bridge.extensions.client_mod import client
from bridge.extensions.client_mod import _runtime
from test_client_mod_api import _FakeConnection, _ok

DOCS = pathlib.Path(__file__).resolve().parents[2] / "docs" / "src" / "client_mod"
FENCE = re.compile(r"```python\n(.*?)```", re.DOTALL)

RESULTS: dict[str, Any] = {
    "raycast.cast": {"hit": False},
    "client.pref.get": {"value": None},
    "ui.prompt.confirm": {"accepted": False, "remember": False, "timed_out": True},
}


def _respond(method: str, args: list[Any]) -> Any:
    if method == "sendCommand":
        return _ok(RESULTS.get(args[1], {}))
    if method == "getPermissions":
        return []
    if method == "setPermissions":
        return _ok({"accepted": True})
    return _ok({})


class _FakePlayer:
    name = "Steve"

    async def send_message(self, message: str) -> None:
        return None


class _FakeServer:
    players: list[object] = []


class _FakeStream:
    async def read(self, n: int) -> bytes:
        return b""


class _FakeProcess:
    stdout = _FakeStream()

    async def wait(self) -> int:
        return 0

    def kill(self) -> None:
        return None


async def _fake_exec(*args: Any, **kwargs: Any) -> _FakeProcess:
    return _FakeProcess()


def _fixtures() -> dict[str, Any]:
    return {
        "player": _FakePlayer(),
        "server": _FakeServer(),
        "source": "pjb.log('hi');",
        "name": "hud.js",
        "pcm_chunks": [b"\x00" * 4096, b"\x01" * 4096],
        "BANNER_PNG_B64": "AAAA",
        "ICON_PNG_B64": "AAAA",
        "open": lambda *a, **k: io.StringIO("pjb.log('hud');"),
    }


def _blocks() -> list[tuple[str, int, str]]:
    found: list[tuple[str, int, str]] = []
    for path in sorted(DOCS.glob("*.md")):
        for index, match in enumerate(FENCE.finditer(path.read_text(encoding="utf-8")), start=1):
            found.append((path.name, index, match.group(1)))
    return found


class ClientModDocExamplesTest(unittest.TestCase):
    def setUp(self) -> None:
        self._saved = _runtime._connection
        self._saved_debug = client.defaults.debug
        _runtime._connection = _FakeConnection(_respond)  # type: ignore[assignment]

    def tearDown(self) -> None:
        _runtime._connection = self._saved
        client.defaults.debug = self._saved_debug

    def test_every_python_example_runs(self) -> None:
        blocks = _blocks()
        self.assertGreater(len(blocks), 10, "expected python examples in docs/src/client_mod")
        failures: list[str] = []
        for doc, index, code in blocks:
            body = "async def __example__():\n" + textwrap.indent(code, "    ") + "\n    return None\n"
            namespace: dict[str, Any] = dict(_fixtures())
            try:
                compiled = compile(body, f"{doc}#{index}", "exec")
            except SyntaxError as exc:
                failures.append(f"{doc}#{index}: syntax error: {exc}")
                continue
            with mock.patch("shutil.which", return_value="/usr/bin/ffmpeg"), \
                    mock.patch("asyncio.create_subprocess_exec", _fake_exec):
                try:
                    exec(compiled, namespace)
                    asyncio.run(namespace["__example__"]())
                except Exception as exc:  # noqa: BLE001 - report every failing example
                    failures.append(f"{doc}#{index}: {type(exc).__name__}: {exc}")
        self.assertEqual([], failures)


if __name__ == "__main__":
    unittest.main()
