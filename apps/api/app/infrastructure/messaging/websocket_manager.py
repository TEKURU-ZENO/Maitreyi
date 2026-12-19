import asyncio
from collections import defaultdict, deque
from typing import Any

from fastapi import WebSocket


class InterviewWebSocketManager:
    """Manages authenticated interview room WebSocket connections, ordering, and deduplication."""

    def __init__(self) -> None:
        self._rooms: dict[str, set[WebSocket]] = defaultdict(set)
        self._recent_client_msg_ids: dict[str, deque[str]] = defaultdict(lambda: deque(maxlen=200))

    async def connect(self, interview_id: str, websocket: WebSocket, subprotocol: str | None = None) -> None:
        await websocket.accept(subprotocol=subprotocol)
        self._rooms[interview_id].add(websocket)

    def disconnect(self, interview_id: str, websocket: WebSocket) -> None:
        conns = self._rooms.get(interview_id)
        if conns:
            conns.discard(websocket)
            if not conns:
                self._rooms.pop(interview_id, None)

    def is_duplicate_client_message(self, interview_id: str, message_id: str | None) -> bool:
        if not message_id:
            return False
        seen = self._recent_client_msg_ids[interview_id]
        if message_id in seen:
            return True
        seen.append(message_id)
        return False

    async def broadcast(self, interview_id: str, event_envelope: dict[str, Any]) -> None:
        conns = list(self._rooms.get(interview_id, set()))
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(event_envelope)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(interview_id, ws)

    def broadcast_from_sync(self, interview_id: str, event_envelope: dict[str, Any]) -> None:
        if interview_id not in self._rooms:
            return
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(self.broadcast(interview_id, event_envelope))
        except RuntimeError:
            # Running in synchronous threadpool worker without active loop in current thread
            pass


ws_manager = InterviewWebSocketManager()
