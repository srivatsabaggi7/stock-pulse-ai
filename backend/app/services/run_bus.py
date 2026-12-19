"""In-process async SSE event bus and run status registry for LangGraph threads."""

from __future__ import annotations

import asyncio
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any, Literal

from backend.app.models.schemas import SSEEventPayload


class RunEventBus:
    """Buffers and fans out SSE events per LangGraph thread_id."""

    def __init__(self) -> None:
        self._history: dict[str, list[SSEEventPayload]] = defaultdict(list)
        self._subscribers: dict[str, list[asyncio.Queue[SSEEventPayload | None]]] = defaultdict(list)
        self._run_meta: dict[str, dict[str, Any]] = {}
        self._interrupted_threads: set[str] = set()

    def mark_interrupt_emitted(self, thread_id: str) -> bool:
        """Return True if this is the first interrupt emission for thread_id."""
        if thread_id in self._interrupted_threads:
            return False
        self._interrupted_threads.add(thread_id)
        return True

    def register_run(self, thread_id: str, run_id: str) -> None:
        self._run_meta[thread_id] = {
            "thread_id": thread_id,
            "run_id": run_id,
            "status": "RUNNING",
        }

    def set_status(self, thread_id: str, status: str) -> None:
        if thread_id in self._run_meta:
            self._run_meta[thread_id]["status"] = status

    def get_meta(self, thread_id: str) -> dict[str, Any] | None:
        return self._run_meta.get(thread_id)

    async def publish(
        self,
        *,
        thread_id: str,
        run_id: str,
        event_type: Literal["node_start", "node_complete", "interrupt", "completed", "error"],
        node: str,
        status: str,
        message: str,
        latency_ms: float = 0.0,
        evidence: list[dict[str, Any]] | None = None,
        data: dict[str, Any] | None = None,
    ) -> SSEEventPayload:
        payload = SSEEventPayload(
            event_type=event_type,
            thread_id=thread_id,
            run_id=run_id,
            node=node,
            status=status,
            latency_ms=round(latency_ms, 1),
            message=message,
            evidence=evidence or [],
            data=data or {},
            timestamp=datetime.now(UTC).isoformat(),
        )
        self._history[thread_id].append(payload)
        for queue in list(self._subscribers.get(thread_id, [])):
            await queue.put(payload)
        return payload

    def get_history(self, thread_id: str) -> list[SSEEventPayload]:
        return list(self._history.get(thread_id, []))

    def subscribe(self, thread_id: str) -> tuple[list[SSEEventPayload], asyncio.Queue[SSEEventPayload | None]]:
        queue: asyncio.Queue[SSEEventPayload | None] = asyncio.Queue()
        self._subscribers[thread_id].append(queue)
        return self.get_history(thread_id), queue

    def unsubscribe(self, thread_id: str, queue: asyncio.Queue[SSEEventPayload | None]) -> None:
        subs = self._subscribers.get(thread_id, [])
        if queue in subs:
            subs.remove(queue)


run_event_bus = RunEventBus()
