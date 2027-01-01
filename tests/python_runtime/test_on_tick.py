"""Scheduling behavior of @task and @on_tick."""
from __future__ import annotations

import asyncio
import types
import unittest
from unittest.mock import patch

import bridge
import bridge.decorators as decorators


class _FakeConnection:
    _thread = types.SimpleNamespace(is_alive=lambda: True)

    def __init__(self, loop: asyncio.AbstractEventLoop) -> None:
        self._loop = loop
        self.handlers = {}

    def on(self, name, handler):
        self.handlers[name] = handler


class ScheduledTaskTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self) -> None:
        self.fake = _FakeConnection(asyncio.get_running_loop())
        self.waits: list[int] = []

        async def after(ticks: int = 1) -> None:
            self.waits.append(ticks)
            await asyncio.sleep(0.001)

        for patcher in (
            patch.object(decorators, "_connection", self.fake),
            patch.object(bridge, "server", types.SimpleNamespace(after=after)),
        ):
            patcher.start()
            self.addCleanup(patcher.stop)

    async def _boot(self) -> None:
        await self.fake.handlers["server_boot"](None)

    async def test_on_tick_counts_calls_after_boot(self) -> None:
        seen: list[int] = []

        @decorators.on_tick(interval=3, delay=7)
        def tick(event):
            seen.append(event.tick)

        self.assertEqual("tick", tick.__name__)
        await self._boot()
        await asyncio.sleep(0.05)
        tick.cancel()
        self.assertEqual([1, 2, 3], seen[:3])
        self.assertEqual([7, 3, 3], self.waits[:3])

    async def test_starts_without_server_boot_after_a_reload(self) -> None:
        for decorator in (decorators.task, decorators.on_tick):
            with self.subTest(decorator=decorator.__name__):
                called = asyncio.Event()
                scheduled = decorator(lambda *_: called.set())
                await asyncio.wait_for(called.wait(), 2)
                scheduled.cancel()

    async def test_cancel_stops_runs_and_start_resumes_them(self) -> None:
        calls = 0

        @decorators.task(interval=1)
        async def work():
            nonlocal calls
            calls += 1

        await self._boot()
        await asyncio.sleep(0.02)
        work.cancel()
        self.assertTrue(work.cancelled)
        stopped = calls
        self.assertGreater(stopped, 0)
        await asyncio.sleep(0.02)
        self.assertEqual(stopped, calls)

        work.start()
        work.start()
        self.assertFalse(work.cancelled)
        await asyncio.sleep(0.02)
        self.assertGreater(calls, stopped)
        work.cancel()

    async def test_cancel_before_boot_prevents_automatic_start(self) -> None:
        calls: list[int] = []
        work = decorators.task(lambda: calls.append(1))
        work.cancel()
        await self._boot()
        await asyncio.sleep(0.3)
        self.assertEqual([], calls)

    async def test_cancel_lets_the_current_run_finish(self) -> None:
        finished: list[int] = []

        @decorators.task(interval=1)
        async def work():
            work.cancel()
            await asyncio.sleep(0.01)
            finished.append(1)

        await self._boot()
        await asyncio.sleep(0.05)
        self.assertEqual([1], finished)

    async def test_restart_during_a_run_does_not_overlap(self) -> None:
        active = peak = 0

        @decorators.task(interval=1)
        async def work():
            nonlocal active, peak
            active += 1
            peak = max(peak, active)
            work.cancel()
            work.start()
            await asyncio.sleep(0.005)
            active -= 1

        await self._boot()
        await asyncio.sleep(0.05)
        work.cancel()
        self.assertEqual(1, peak)

    async def test_errors_do_not_stop_the_schedule(self) -> None:
        calls = 0

        @decorators.task(interval=1)
        def work():
            nonlocal calls
            calls += 1
            raise RuntimeError("expected")

        with patch.object(decorators, "print"):
            await self._boot()
            await asyncio.sleep(0.03)
        work.cancel()
        self.assertGreater(calls, 1)

    async def test_calling_the_task_runs_the_function_directly(self) -> None:
        work = decorators.task(lambda: "result")
        work.cancel()
        self.assertEqual("result", work())


class TickEventTest(unittest.TestCase):
    def test_tick_event_reports_counter(self) -> None:
        event = decorators.TickEvent(7)
        self.assertEqual(7, event.tick)
        self.assertIn("tick=7", repr(event))


if __name__ == "__main__":
    unittest.main()
