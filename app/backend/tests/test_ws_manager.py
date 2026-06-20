"""Tests for the WebSocket ConnectionManager broadcast/concurrency behavior."""
from __future__ import annotations

import asyncio

from app.backend.websocket.manager import ConnectionManager


class FakeWS:
    def __init__(self, *, fail: bool = False) -> None:
        self.sent: list[dict] = []
        self.fail = fail
        self.accepted = False

    async def accept(self) -> None:
        self.accepted = True

    async def send_json(self, message: dict) -> None:
        await asyncio.sleep(0)  # force a yield so interleaving is exercised
        if self.fail:
            raise RuntimeError("send failed")
        self.sent.append(message)


def test_broadcast_delivers_to_all_and_drops_failed():
    async def scenario():
        m = ConnectionManager()
        good, bad = FakeWS(), FakeWS(fail=True)
        await m.connect(good)
        await m.connect(bad)
        await m.broadcast({"x": 1})
        return m, good, bad

    m, good, bad = asyncio.run(scenario())
    assert good.sent == [{"x": 1}]
    assert good in m.active
    assert bad not in m.active


def test_connect_during_broadcast_is_serialized():
    async def scenario():
        m = ConnectionManager()
        existing = FakeWS()
        await m.connect(existing)
        newcomer = FakeWS()
        # Broadcast yields inside send_json; the concurrent connect must wait
        # on the lock rather than mutating active mid-iteration.
        await asyncio.gather(m.broadcast({"n": 1}), m.connect(newcomer))
        return m, existing, newcomer

    m, existing, newcomer = asyncio.run(scenario())
    assert {"n": 1} in existing.sent
    assert newcomer in m.active
    assert newcomer.accepted is True


def test_disconnect_removes_connection():
    async def scenario():
        m = ConnectionManager()
        ws = FakeWS()
        await m.connect(ws)
        await m.disconnect(ws)
        return m, ws

    m, ws = asyncio.run(scenario())
    assert ws not in m.active
    assert m.active == []
