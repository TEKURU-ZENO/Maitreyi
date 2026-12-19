from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.infrastructure.database.base import utc_now
from app.infrastructure.database.session import get_db
from app.infrastructure.messaging.websocket_manager import ws_manager
from app.modules.auth.dependencies import authenticate_token_string
from app.modules.auth.service import consume_websocket_ticket
from app.modules.interviews.service import (
    compute_remaining_seconds,
    get_owned_interview,
)
from app.modules.orchestration.event_store import list_interview_events

ws_router = APIRouter(tags=["websockets"])


def _extract_subprotocol_ticket(websocket: WebSocket) -> tuple[str | None, str | None]:
    raw_proto = websocket.headers.get("sec-websocket-protocol", "")
    if not raw_proto:
        return None, None
    parts = [p.strip() for p in raw_proto.split(",") if p.strip()]
    accepted_proto = "maitreyi.v1" if "maitreyi.v1" in parts else None
    for part in parts:
        if part.startswith("ticket."):
            return part[len("ticket.") :], accepted_proto
    return None, accepted_proto


@ws_router.websocket("/ws/interviews/{interview_id}")
async def interview_room_websocket(
    websocket: WebSocket,
    interview_id: str,
    ticket: str | None = Query(default=None),
    token: str | None = Query(default=None, include_in_schema=False),
    after_sequence: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> None:
    """
    Hardened WebSocket authentication (P0.3):
      1. Preferred: `Sec-WebSocket-Protocol: maitreyi.v1, ticket.<60s-single-use-ticket>` (zero credentials in URL!)
      2. Supported: `?ticket=<60s-single-use-ticket>` (consumed immediately on handshake)
      3. Non-browser clients: `Authorization: Bearer <jwt>` HTTP header
      4. Raw `?token=<jwt>` URL query is strictly blocked in production.
    """
    settings = get_settings()
    sub_ticket, accepted_subprotocol = _extract_subprotocol_ticket(websocket)
    effective_ticket = sub_ticket or ticket

    auth_header = websocket.headers.get("authorization", "")
    header_jwt: str | None = None
    if auth_header.lower().startswith("bearer "):
        header_jwt = auth_header.split(" ", 1)[1].strip()

    try:
        if effective_ticket:
            user = consume_websocket_ticket(db, effective_ticket, interview_id)
        elif header_jwt:
            user = authenticate_token_string(header_jwt, db)
        elif token and settings.environment != "production":
            user = authenticate_token_string(token, db)
        else:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

        interview = get_owned_interview(db, user, interview_id, allow_recruiter=True)
    except Exception:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect(interview_id, websocket, subprotocol=accepted_subprotocol)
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
