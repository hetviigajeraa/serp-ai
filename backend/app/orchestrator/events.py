"""In-process publish/subscribe bus for real-time audit progress (consumed via SSE)."""
from __future__ import annotations

import asyncio
import itertools
from collections import defaultdict, deque
from datetime import datetime, timezone
from typing import Any, AsyncIterator

TERMINAL = {"audit_completed", "audit_failed", "audit_cancelled"}


class EventBus:
    def __init__(self, history: int = 1000):
        self._subs: dict[int, set[asyncio.Queue]] = defaultdict(set)
        self._history: dict[int, deque] = defaultdict(lambda: deque(maxlen=history))
        self._seq = itertools.count(1)

    def publish(self, audit_id: int, event: dict[str, Any]) -> dict[str, Any]:
        event = {"id": next(self._seq), "audit_id": audit_id, "ts": datetime.now(timezone.utc).isoformat(), **event}
        self._history[audit_id].append(event)
        for q in list(self._subs[audit_id]):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass
        return event

    def history(self, audit_id: int) -> list[dict]:
        return list(self._history.get(audit_id, []))

    async def subscribe(self, audit_id: int, *, heartbeat: float = 15.0) -> AsyncIterator[dict]:
        q: asyncio.Queue = asyncio.Queue(maxsize=5000)
        self._subs[audit_id].add(q)
        try:
            for ev in self.history(audit_id):
                yield ev
                if ev.get("type") in TERMINAL:
                    return
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=heartbeat)
                except asyncio.TimeoutError:
                    yield {"type": "heartbeat", "audit_id": audit_id}
                    continue
                yield ev
                if ev.get("type") in TERMINAL:
                    return
        finally:
            self._subs[audit_id].discard(q)


bus = EventBus()
