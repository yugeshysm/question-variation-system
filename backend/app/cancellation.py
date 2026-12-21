"""Per-request cancellation for sync FastAPI workers calling async Ollama I/O."""
import asyncio
from contextvars import ContextVar
from uuid import UUID

import httpx
from backend.app.job_store import request_stop
from anyio import to_thread
from anyio import from_thread
from fastapi import Header, HTTPException, Request

from backend.app.config import settings


class Job:
    def __init__(self, request, job_id=None):
        self.job_id = job_id
        self.registration = None
        self.request = request
        self.cancelled = asyncio.Event()
        self.sealed = False

    async def checkpoint(self, seal=False):
        disconnected = await self.request.is_disconnected()
        remote = False
        if self.registration is not None and not disconnected and not self.cancelled.is_set():
            remote = await to_thread.run_sync(self.registration.check, seal)
        if disconnected or remote or self.cancelled.is_set():
            raise HTTPException(409, "Request cancelled.")
        if seal:
            self.sealed = True

    async def post(self, url, payload):
        await self.checkpoint()
        try:
            async with httpx.AsyncClient(timeout=settings.ollama_timeout, trust_env=False) as client:
                response = asyncio.create_task(client.post(url, json=payload))
                stop = asyncio.create_task(self.cancelled.wait())
                try:
                    while not response.done():
                        await asyncio.wait((response, stop), timeout=0.2,
                                           return_when=asyncio.FIRST_COMPLETED)
                        await self.checkpoint()
                    return response.result().raise_for_status()
                finally:
                    # Cancelling the HTTP task closes the socket, signalling Ollama to stop.
                    response.cancel()
                    stop.cancel()
                    await asyncio.gather(response, stop, return_exceptions=True)
        except httpx.TimeoutException as exc:
            raise TimeoutError("Model timed out") from exc
        except httpx.ConnectError as exc:
            raise ConnectionError("Model unavailable") from exc
        except httpx.HTTPError as exc:
            raise RuntimeError("Model request failed") from exc


current: ContextVar[Job | None] = ContextVar("inference_job", default=None)
active: dict[UUID, Job] = {}


async def track_job(request: Request, x_job_id: UUID | None = Header(None)):
    job = Job(request, x_job_id)
    if x_job_id is not None:
        if x_job_id in active:
            raise HTTPException(409, "Duplicate request identifier.")
        active[x_job_id] = job
    token = current.set(job)
    try:
        yield
    finally:
        current.reset(token)
        if x_job_id is not None:
            active.pop(x_job_id, None)


async def cancel_job(x_job_id: UUID = Header(...)):
    job = active.get(x_job_id)
    if job is None:
        if await to_thread.run_sync(request_stop, x_job_id):
            return {"status": "cancelling"}
        raise HTTPException(404, "No active request with that identifier.")
    if job.sealed:
        raise HTTPException(409, "Already finalizing the result.")
    job.cancelled.set()
    return {"status": "cancelling"}


def finalize():
    job = current.get()
    if job is not None:
        from_thread.run(job.checkpoint, True)
