"""Single-worker project rooms. Events are invalidations, REST remains authoritative."""
import asyncio
import json
import time
from collections import Counter

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from starlette.concurrency import run_in_threadpool

from .. import config
from ..database import SessionLocal
from ..models import ErrorTrace, Project, StudyAsset
from ..services.uploads import DEVICE_SOURCES

router = APIRouter()
_rooms: dict[str, dict[WebSocket, str]] = {}
_locks: dict[WebSocket, asyncio.Lock] = {}


def _event(name: str, payload: dict, sender: str = "server") -> dict:
    return {"event": name, "sender": sender, "timestamp": int(time.time()), "payload": payload}


async def _send(socket: WebSocket, message: dict) -> bool:
    lock = _locks.get(socket)
    if not lock:
        return False
    try:
        async with lock:
            await asyncio.wait_for(socket.send_json(message), timeout=3)
        return True
    except (OSError, WebSocketDisconnect, RuntimeError, TimeoutError):
        await _close(socket, 1011)
        return False


async def _close(socket: WebSocket, code: int):
    try:
        await asyncio.wait_for(socket.close(code), timeout=2)
    except (OSError, WebSocketDisconnect, RuntimeError, TimeoutError):
        pass


async def broadcast(project_id: str, event: str, payload: dict, sender: str = "server"):
    # FastAPI 在提交成功后通过异步后台任务调用，所有连接仅在同一事件循环内操作。
    message = _event(event, payload, sender)
    await asyncio.gather(*(_send(s, message) for s in list(_rooms.get(project_id, {}))))


async def close_project(project_id: str):
    await asyncio.gather(*(_close(s, 4404) for s in list(_rooms.get(project_id, {}))))


async def _presence(project_id: str):
    counts = Counter(_rooms.get(project_id, {}).values())
    await broadcast(project_id, "ROOM_STATE", {"devices": dict(counts)})


def _exists(project_id: str, kind: str = "project", item_id: str = "") -> bool:
    with SessionLocal() as db:
        if kind == "project":
            return db.get(Project, project_id) is not None
        row = db.get(StudyAsset if kind == "asset" else ErrorTrace, item_id)
        return row is not None and row.project_id == project_id


async def _handoff(socket: WebSocket, project_id: str, device: str, payload: dict):
    target, kind, item_id = (payload.get(k) for k in ("target_device", "focus_type", "target_id"))
    if (not isinstance(target, str) or target not in DEVICE_SOURCES or target == device
            or kind not in ("asset", "trace") or not isinstance(item_id, str) or not 1 <= len(item_id) <= 48):
        await _send(socket, _event("ERROR", {"message": "接续参数有误，请选择其他设备和有效记录"}))
        return
    if not await run_in_threadpool(_exists, project_id, kind, item_id):
        await _send(socket, _event("ERROR", {"message": "当前项目中没有这条记录，请刷新后重试"}))
        return
    peers = [s for s, name in _rooms.get(project_id, {}).items() if name == target]
    clean = {"target_device": target, "focus_type": kind, "target_id": item_id}
    event = _event("HANDOFF_FOCUS", clean, device)
    sent = sum(await asyncio.gather(*(_send(peer, event) for peer in peers)))
    await _send(socket, _event("HANDOFF_RESULT", {**clean, "sent": sent}))


@router.websocket("/ws/{project_id}")
async def connect(socket: WebSocket, project_id: str, device: str = ""):
    origin = socket.headers.get("origin")
    if device not in DEVICE_SOURCES or (origin and origin not in config.CORS_ORIGINS and "*" not in config.CORS_ORIGINS):
        await socket.close(code=1008)
        return
    if not await run_in_threadpool(_exists, project_id):
        await socket.close(code=1008)
        return

    await socket.accept()
    room = _rooms.setdefault(project_id, {})
    room[socket] = device
    _locks[socket] = asyncio.Lock()
    try:
        await _presence(project_id)
        while True:
            frame = await asyncio.wait_for(socket.receive(), timeout=65)
            if frame["type"] == "websocket.disconnect":
                break
            raw = frame.get("text")
            if not isinstance(raw, str) or len(raw) > 4096:
                await _close(socket, 1008)
                break
            try:
                message = json.loads(raw)
            except (ValueError, RecursionError):
                message = None
            if not isinstance(message, dict) or not isinstance(message.get("payload", {}), dict):
                await _send(socket, _event("ERROR", {"message": "消息格式有误"}))
            elif message.get("event") == "PING":
                await _send(socket, _event("PONG", {}))
            elif message.get("event") == "HANDOFF_FOCUS":
                await _handoff(socket, project_id, device, message.get("payload", {}))
            else:
                await _send(socket, _event("ERROR", {"message": "不支持该事件"}))
    except TimeoutError:
        await _close(socket, 1001)
    except (WebSocketDisconnect, RuntimeError, OSError):
        pass
    finally:
        _locks.pop(socket, None)
        room.pop(socket, None)
        if room:
            await _presence(project_id)
        else:
            _rooms.pop(project_id, None)
