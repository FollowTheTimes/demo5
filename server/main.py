import asyncio
import json
import re
from typing import Literal
from urllib.parse import quote

from fastapi import HTTPException
from fastapi.responses import FileResponse, Response, StreamingResponse
from pydantic import BaseModel, Field, ValidationError

from .base import app, mount, save, load, new_id
from .planning import Brief, interpret
from .workflow import JOBS, launch
from .research import SHOTS
from .documents import document


class Prompt(BaseModel):
    text: str = Field(min_length=1, max_length=900)
    id: str | None = None


class Command(BaseModel):
    revision: int
    action: Literal["pause", "resume", "stop", "revise", "retry"]
    brief: Brief | None = None


@app.post("/api/interpret")
async def parse(body: Prompt):
    prev = load(body.id)["versions"][-1] if body.id else None
    try:
        return await interpret(
            body.text,
            prev["brief"] if prev else None,
            [v["hotel"] for v in prev["venues"]] if prev else [],
        )
    except ValidationError:
        raise HTTPException(422, "请检查预算、人数和城市名称。")


@app.post("/api/runs")
async def create(brief: Brief):
    return launch(
        {"id": new_id(), "revision": 0, "versions": [], "seq": 0}, brief.model_dump()
    )


@app.get("/api/runs/{sid}")
async def current(sid: str):
    run = load(sid)
    if run["status"] in ("running", "paused") and sid not in JOBS:
        run["status"] = run["versions"][-1]["status"] = "failed"
        run["seq"] += 1
        save(run)
    return run


@app.post("/api/runs/{sid}/commands")
async def command(sid: str, body: Command):
    run = await current(sid)
    if run["revision"] != body.revision:
        raise HTTPException(409, "已有新版本，请核对最新条件。")
    v = run["versions"][-1]
    if body.action == "revise" and body.brief:
        return launch(run, body.brief.model_dump())
    if body.action == "retry":
        return launch(run, v["brief"], refresh=True)
    transition = {
        ("running", "pause"): "paused",
        ("paused", "resume"): "running",
        ("running", "stop"): "stopped",
        ("paused", "stop"): "stopped",
    }
    state = transition.get((run["status"], body.action))
    if not state:
        raise HTTPException(409, "当前任务状态已变化。")
    if state == "stopped" and sid in JOBS:
        JOBS[sid].cancel()
    run["status"] = v["status"] = state
    run["seq"] += 1
    save(run)
    return run


@app.get("/api/runs/{sid}/events")
async def events(sid: str, after: int = 0):
    await current(sid)

    async def stream():
        seq = after
        while True:
            run = await current(sid)
            if run["seq"] > seq:
                seq = run["seq"]
                yield f"id: {seq}\ndata: {json.dumps(run, ensure_ascii=False)}\n\n"
            if run["status"] not in ("running", "paused"):
                return
            await asyncio.sleep(0.45)

    return StreamingResponse(
        stream(), media_type="text/event-stream", headers={"X-Accel-Buffering": "no"}
    )


@app.get("/api/evidence/{name}")
def image(name: str):
    if not re.fullmatch(r"[a-f0-9]{32}\.jpg", name) or not (SHOTS / name).is_file():
        raise HTTPException(404)
    return FileResponse(SHOTS / name)


@app.get("/api/runs/{sid}/versions/{revision}/exports/{kind}")
def export(sid: str, revision: int, kind: Literal["plan", "budget", "checklist"]):
    run = load(sid)
    if not 1 <= revision <= run["revision"]:
        raise HTTPException(404)
    v = run["versions"][revision - 1]
    suffix = "docx" if kind == "plan" else "xlsx"
    title = {"plan": "发布会策划", "budget": "预算", "checklist": "执行清单"}[kind]
    filename = quote(f"弦光ONE_{title}_v{revision}.{suffix}")
    return Response(
        document(v, kind),
        media_type="application/octet-stream",
        headers={"Content-Disposition": "attachment; filename*=UTF-8''" + filename},
    )


mount()
