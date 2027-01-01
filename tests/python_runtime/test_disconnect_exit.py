"""Script processes must exit when the server side of the pipe disappears."""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path

RUNTIME = Path(__file__).resolve().parents[2] / "src/main/resources/python"


class DisconnectExitTest(unittest.TestCase):
    def _run_until_disconnect(self, script: str, wait_for: str) -> tuple[int, Path]:
        """Run *script*, close its stdin after a *wait_for* message, and return its exit code."""
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        directory = Path(temp.name)
        # Shadow msgpack so the protocol stays JSON and is easy to read here.
        (directory / "msgpack.py").write_text("raise ImportError\n")
        script_path = directory / "script.py"
        script_path.write_text(script)
        process = subprocess.Popen(
            [sys.executable, "-u", str(RUNTIME / "runner.py"), str(script_path)],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            cwd=directory,
            env={**os.environ, "PYJAVABRIDGE_RUNTIME": str(RUNTIME), "PYJAVABRIDGE_SCRIPT": str(script_path)},
        )
        assert process.stdin is not None and process.stdout is not None
        self.addCleanup(process.stdout.close)
        self.addCleanup(process.wait)
        self.addCleanup(process.kill)
        deadline = threading.Timer(20, process.kill)
        deadline.start()
        self.addCleanup(deadline.cancel)

        while True:
            header = process.stdout.read(4)
            self.assertEqual(4, len(header), f"script exited before sending {wait_for}")
            message = json.loads(process.stdout.read(struct.unpack("!I", header)[0]))
            if message["type"] == wait_for:
                break
            if "id" in message:
                reply = json.dumps({"type": "error", "id": message["id"], "message": "no server"}).encode()
                process.stdin.write(struct.pack("!I", len(reply)) + reply)
                process.stdin.flush()

        process.stdin.close()
        return process.wait(timeout=15), directory

    def test_idle_script_runs_shutdown_handlers_and_exits(self) -> None:
        code, directory = self._run_until_disconnect(
            "import bridge\n"
            "async def stop(_):\n"
            "    with open('stopped', 'a') as f: f.write('x')\n"
            "bridge._connection.on('shutdown', stop)\n",
            "ready",
        )
        self.assertEqual(0, code)
        self.assertEqual("x", (directory / "stopped").read_text())

    def test_disconnect_during_startup_exits(self) -> None:
        self._run_until_disconnect("", "handshake")

    def test_blocked_event_loop_is_force_exited(self) -> None:
        code, _ = self._run_until_disconnect(
            "import asyncio, time\n"
            "asyncio.get_event_loop().call_later(0, time.sleep, 600)\n",
            "ready",
        )
        self.assertEqual(1, code)


if __name__ == "__main__":
    unittest.main()
