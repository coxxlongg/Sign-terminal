"""HTTP-API для фронта. Запуск: uv run uvicorn staff_app.api:app --host 0.0.0.0 --port 8000"""
import asyncio
import json
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from . import history, storage
from .backend import Backend, NoConnection

POLL_S = 0.3  # как часто проверяем новые MQTT-сообщения


class ReplyIn(BaseModel):
    text: str
    source: str = "text"  # text / quick / voice


class Hub:
    """Рассылает снимок состояния всем открытым вкладкам (SSE)."""

    def __init__(self, backend: Backend) -> None:
        self.backend = backend
        self.queues: set[asyncio.Queue] = set()
        self.last: dict = {}

    async def run(self) -> None:
        while True:
            self.backend.poll()
            snap = self.backend.snapshot()
            if snap != self.last:  # шлём только если что-то изменилось
                self.last = snap
                for queue in self.queues:
                    queue.put_nowait(snap)
            await asyncio.sleep(POLL_S)


@asynccontextmanager
async def lifespan(app: FastAPI):
    backend = Backend()
    backend.start()
    hub = Hub(backend)
    task = asyncio.create_task(hub.run())
    app.state.backend, app.state.hub = backend, hub
    yield
    task.cancel()


app = FastAPI(title="Staff API", lifespan=lifespan)


def get_backend(request: Request) -> Backend:
    return request.app.state.backend


def sse(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


# --- диалог (текущее состояние) ---

@app.get("/api/state")
async def get_state(backend: Backend = Depends(get_backend)):
    return backend.snapshot()


@app.get("/api/stream")
async def stream(request: Request):
    hub: Hub = request.app.state.hub
    queue: asyncio.Queue = asyncio.Queue()
    hub.queues.add(queue)

    async def events():
        try:
            yield sse(request.app.state.backend.snapshot())
            while not await request.is_disconnected():
                try:
                    yield sse(await asyncio.wait_for(queue.get(), timeout=15))
                except asyncio.TimeoutError:
                    yield ": ping\n\n"  # чтобы соединение не закрывали прокси
        finally:
            hub.queues.discard(queue)

    headers = {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"}
    return StreamingResponse(events(), media_type="text/event-stream", headers=headers)


@app.post("/api/reply")
async def post_reply(body: ReplyIn, backend: Backend = Depends(get_backend)):
    try:
        backend.reply(body.text.strip(), body.source)
    except NoConnection:
        raise HTTPException(503, "Нет связи с брокером")
    return {"ok": True}


@app.post("/api/alarm/ack")
async def ack_alarm(backend: Backend = Depends(get_backend)):
    backend.ack_alarm()
    return {"ok": True}


@app.post("/api/notice/ack")
async def ack_notice(backend: Backend = Depends(get_backend)):
    backend.ack_notice()
    return {"ok": True}


# --- история ---

@app.get("/api/stats")
async def get_stats():
    return history.stats(storage.read_all())


@app.get("/api/dialogs")
async def get_dialogs():
    return history.list_dialogs(storage.read_all())


@app.get("/api/dialogs/{dialog_id}")
async def get_dialog(dialog_id: str):
    return history.get_dialog(storage.read_all(), dialog_id)


@app.delete("/api/dialogs/{dialog_id}")
async def delete_dialog(dialog_id: str, backend: Backend = Depends(get_backend)):
    if backend.state.active and dialog_id == backend.state.dialog_id:
        raise HTTPException(409, "Диалог ещё идёт")
    storage.delete_dialog(dialog_id)
    return {"ok": True}


@app.delete("/api/dialogs")
async def delete_all_dialogs(backend: Backend = Depends(get_backend)):
    keep = backend.state.dialog_id if backend.state.active else None
    storage.delete_all(keep)
    return {"ok": True}
