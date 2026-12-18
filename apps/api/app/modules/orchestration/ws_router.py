from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.infrastructure.database.base import utc_now
from app.infrastructure.database.session import get_db
from app.infrastructure.messaging.websocket_manager import ws_manager
from app.modules.auth.dependencies import authenticate_token_string
from app.modules.interviews.service import (
    compute_remaining_seconds,
    get_owned_interview,
)
from app.modules.orchestration.event_store import list_interview_events

ws_router = APIRouter(tags=["websockets"])


@ws_router.websocket("/ws/interviews/{interview_id}")
async def interview_room_websocket(
    websocket: WebSocket,
    interview_id: str,
    token: str | None = Query(default=None),
    after_sequence: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> None:
    auth_header = websocket.headers.get("authorization", "")
    raw_token = token
    if not raw_token and auth_header.lower().startswith("bearer "):
        raw_token = auth_header.split(" ", 1)[1].strip()

    if not raw_token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        user = authenticate_token_string(raw_token, db)
        interview = get_owned_interview(db, user, interview_id, allow_recruiter=True)
    except Exception:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect(interview_id, websocket)
    try:
        missed_events = list_interview_events(db, interview.id, after_sequence=after_sequence)
        await websocket.send_json(
            {
                "type": "session.synchronized",
                "interview_id": interview.id,
                "status": interview.status,
                "active_question_index": interview.active_question_index,
                "remaining_seconds": compute_remaining_seconds(interview),
                "server_time": utc_now().isoformat(),
                "missed_events": [
                    {
                        "event_id": ev.id,
                        "sequence": ev.sequence,
                        "type": ev.event_type,
                        "actor": ev.actor,
                        "payload": ev.payload,
                    }
                    for ev in missed_events
                ],
            }
        )

        while True:
            msg = await websocket.receive_json()
            msg_type = msg.get("type")
            msg_id = msg.get("message_id")

            if ws_manager.is_duplicate_client_message(interview_id, msg_id):
                await websocket.send_json({"type": "ack.duplicate_ignored", "message_id": msg_id})
                continue

            if msg_type == "ping":
                await websocket.send_json(
                    {
                        "type": "pong",
                        "server_time": utc_now().isoformat(),
                        "remaining_seconds": compute_remaining_seconds(interview),
                    }
                )
            elif msg_type == "timer.sync":
                db.refresh(interview)
                await websocket.send_json(
                    {
                        "type": "timer.synchronized",
                        "status": interview.status,
                        "remaining_seconds": compute_remaining_seconds(interview),
                        "server_time": utc_now().isoformat(),
                    }
                )
            elif msg_type == "candidate.activity":
                # Client cannot inject trusted state transitions; only presence/typing telemetry is echoed
                await ws_manager.broadcast(
                    interview_id,
                    {
                        "type": "candidate.activity",
                        "user_id": user.id,
                        "activity": str(msg.get("activity", "typing"))[:40],
                        "server_time": utc_now().isoformat(),
                    },
                )
            else:
                await websocket.send_json(
                    {
                        "type": "error.unsupported_client_event",
                        "detail": "Clients cannot directly publish server-authoritative events.",
                    }
                )
    except WebSocketDisconnect:
        ws_manager.disconnect(interview_id, websocket)
    except Exception:
        ws_manager.disconnect(interview_id, websocket)
