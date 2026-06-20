"""Tests for the WebSocket ConnectionManager (per-client queued, serialized sends)."""
from __future__ import annotations

import asyncio

from app.backend.websocket.manager import ConnectionManager, _Connection


class FakeWS:
    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[dict] = []
        self.fail = fail
        self.accepted = False

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, message: dict) -> None:
        if self.fail:
            raise RuntimeError("send failed")
        self.sent.append(message)


def test_broadcast_delivers_to_all():
    async def scenario():
        m = ConnectionManager()
        a, b = FakeWS(), FakeWS()
        await m.connect(a)
        await m.connect(b)
        await m.broadcast({"x": 1})
        await asyncio.sleep(0.02)  # let writer tasks drain their queues
        await m.disconnect(a)
        await m.disconnect(b)
        return a, b

    a, b = asyncio.run(scenario())
    assert a.sent == [{"x": 1}]
    assert b.sent == [{"x": 1}]


def test_failed_send_drops_client():
    async def scenario():
        m = ConnectionManager()
        good, bad = FakeWS(), FakeWS(fail=True)
        await m.connect(good)
        await m.connect(bad)
        await m.broadcast({"x": 1})
        await asyncio.sleep(0.02)
        membership = (good in m._conns, bad in m._conns)
        await m.disconnect(good)
        return good, membership

    good, membership = asyncio.run(scenario())
    assert good.sent == [{"x": 1}]
    assert membership == (True, False)


def test_disconnect_removes_and_stops_writer():
    async def scenario():
        m = ConnectionManager()
        ws = FakeWS()
        await m.connect(ws)
        task = m._conns[ws].task
        await m.disconnect(ws)
        await asyncio.sleep(0)  # allow the cancellation to settle
        return ws in m._conns, task.cancelled() or task.done()

    in_conns, stopped = asyncio.run(scenario())
    assert in_conns is False
    assert stopped is True


def test_connection_queue_drops_oldest_when_full():
    conn = _Connection(FakeWS(), queue_maxsize=2)
    conn.enqueue({"n": 1})
    conn.enqueue({"n": 2})
    conn.enqueue({"n": 3})  # overflow → oldest ({"n": 1}) dropped

    assert conn.queue.qsize() == 2
    assert conn.queue.get_nowait() == {"n": 2}
    assert conn.queue.get_nowait() == {"n": 3}
