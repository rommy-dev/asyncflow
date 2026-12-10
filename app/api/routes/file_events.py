"""WebSocket that follows the processing of a file."""

import asyncio
import uuid
from typing import Any

import redis
from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect, status
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.job import JobStatus
from app.models.user import User
from app.services import job_service
from app.services.exceptions import FileNotFoundError
from app.services.file_service import get_file_or_404
from app.services.notification_service import JobSubscription, get_subscriber

router = APIRouter(prefix="/files", tags=["files"])

AUTH_TIMEOUT_SECONDS = 10
# Without news for this long, read the database in case an event was lost.
RECHECK_SECONDS = 15
FINAL_STATUSES = {JobStatus.DONE.value, JobStatus.FAILED.value}


async def _authenticate(websocket: WebSocket) -> uuid.UUID | None:
    """Read the first message, {"token": "..."}, and return the user id.

    A browser cannot set headers on a WebSocket, and a token in the URL would
    end up in the access logs.
    """
    try:
        message = await asyncio.wait_for(websocket.receive_json(), AUTH_TIMEOUT_SECONDS)
        return decode_access_token(message["token"])
    except (TimeoutError, KeyError, TypeError, ValueError):
        return None


def _read_state(
    file_id: uuid.UUID, user_id: uuid.UUID, db: Session
) -> dict[str, Any] | None:
    """Current state of the user's file, or None if it is not theirs."""
    try:
        if db.get(User, user_id) is None:
            return None
        db_file = get_file_or_404(file_id, user_id, db)
        job = job_service.get_latest_job_for_file(file_id, db)
        if job is None:
            return {"status": db_file.status.value, "result": None, "error": None}
        return {"status": job.status.value, "result": job.result, "error": job.error}
    except FileNotFoundError:
        return None
    finally:
        # Do not keep a database connection while the socket stays open.
        db.close()


async def _send_states(
    websocket: WebSocket,
    subscription: JobSubscription,
    file_id: uuid.UUID,
    user_id: uuid.UUID,
    db: Session,
) -> None:
    """Send the current state, then each change, until the job is over."""
    sent = None
    state = await run_in_threadpool(_read_state, file_id, user_id, db)
    while True:
        if state is not None and state["status"] != sent:
            await websocket.send_json(state)
            sent = state["status"]
        if sent in FINAL_STATUSES:
            return
        state = await subscription.next_event(RECHECK_SECONDS)
        if state is None:
            state = await run_in_threadpool(_read_state, file_id, user_id, db)


async def _wait_for_disconnect(websocket: WebSocket) -> None:
    while (await websocket.receive())["type"] != "websocket.disconnect":
        pass


@router.websocket("/{file_id}/ws")
async def follow_file(
    websocket: WebSocket,
    file_id: uuid.UUID,
    db: Session = Depends(get_db),
    subscribe=Depends(get_subscriber),
) -> None:
    await websocket.accept()
    try:
        user_id = await _authenticate(websocket)
        if user_id is None:
            await websocket.close(
                status.WS_1008_POLICY_VIOLATION, "Authentification requise"
            )
            return
        if await run_in_threadpool(_read_state, file_id, user_id, db) is None:
            await websocket.close(
                status.WS_1008_POLICY_VIOLATION, "Fichier introuvable"
            )
            return

        # Subscribe before reading the state again, so no change falls between.
        async with subscribe(file_id) as subscription:
            sender = asyncio.create_task(
                _send_states(websocket, subscription, file_id, user_id, db)
            )
            listener = asyncio.create_task(_wait_for_disconnect(websocket))
            finished, unfinished = await asyncio.wait(
                {sender, listener}, return_when=asyncio.FIRST_COMPLETED
            )
            for task in unfinished:
                task.cancel()
            await asyncio.gather(*unfinished, return_exceptions=True)
            if sender in finished:
                sender.result()
                await websocket.close()
    except WebSocketDisconnect:
        pass
    except redis.RedisError:
        await websocket.close(status.WS_1011_INTERNAL_ERROR, "Suivi indisponible")
