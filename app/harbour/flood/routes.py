"""A separate local room. Each request observes at most one paid signal."""
from __future__ import annotations
import secrets
import threading
from typing import Literal

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .session import FloodSession, trial
from .hydro import Case, CLEAR, Pulse
from .dispatch import DrainJob
from .metered import PulsedJob, LimitedJob
from .. import operations


class Blockage(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    site: int = Field(ge=0, le=11)
    clog: int = Field(ge=1, le=100)


class RainCell(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    site: int = Field(ge=0, le=11)
    rain: int = Field(ge=0, le=180)
    at: list[int] | None = Field(default=None,min_length=2,max_length=2)


class Exercise(BaseModel):
    """A deliberate operator-authored simulation, separate from the blind room."""
    model_config = ConfigDict(extra="forbid", strict=True)
    rain: int = Field(ge=0, le=180)
    site: int = Field(ge=0, le=11)
    clog: int = Field(ge=0, le=100)
    points: list[Blockage] | None = Field(default=None,max_length=12)
    centre: int = Field(default=CLEAR,ge=0,le=CLEAR)
    cells: list[RainCell] = Field(default_factory=list,max_length=12)


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    expected: int = Field(ge=1)
    episode: str = Field(min_length=1, max_length=32)
    op: Literal["inspect", "forecast", "preview", "execute", "new", "exercise", "restore", "drains", "repair"]
    exercise: Exercise | None = None
    settings: Exercise | None = None
    instrument: int | None = Field(default=None, ge=0, le=48)
    option: str | None = Field(default=None, max_length=16)
    quality: Literal["normal", "weak"] | None = None


def install(app, control, *, drain_policy='pulsed'):
    # Choose the fixed public rig once at startup. No job settings, readings
    # or answer can change it, and no new fields are added to the HTTP API.
    controller = {'original': DrainJob, 'pulsed': PulsedJob, 'limited': LimitedJob}[drain_policy]
    # Normal synchronous handlers run in FastAPI's thread pool. A disconnected
    # request cannot abandon an in-flight solver and release the room lock.
    lock = threading.Lock()
    current = None
    blind = None
    revision = 1

    def snapshot():
        public=dict(**current.snapshot(),revision=revision,exercise=blind is not None)
        if isinstance(current,DrainJob) and blind is None:
            public["phase"]=operations.phase(current)
        return JSONResponse(public)

    @app.get("/api/flood/ready")
    def room_id(request: Request):
        control(request)
        with lock:
            return dict(revision=revision,episode=current.episode if current is not None else "idle",
                        service=isinstance(current,DrainJob) and blind is None)

    @app.get("/api/flood")
    def get_flood(request: Request):
        nonlocal current
        control(request)
        with lock:
            if current is None:
                current = FloodSession(*trial(first=True))
            return snapshot()

    @app.post("/api/flood")
    def step_flood(request: Request, payload: Operation):
        nonlocal current, revision, blind
        control(request)
        with lock:
            room=current.episode if current is not None else "idle"
            if ((current is None and payload.op!="drains") or payload.expected != revision
                    or payload.episode != room):
                raise HTTPException(409, "Refresh the current storm")
            try:
                service=isinstance(current,DrainJob) and blind is None
                if payload.op=="repair" and not service:
                    raise ValueError("Start a service first")
                if service and payload.op not in ("drains","inspect","repair","preview"):
                    raise ValueError("A sealed service cannot be reconfigured during inspection")
                if payload.op=="drains" or service:
                    fields={"op","episode","expected"}
                    if payload.op=="drains":
                        fields.add("settings")
                    if payload.op=="preview":
                        fields.add("option")
                    if payload.model_fields_set!=fields:
                        raise ValueError("No hidden settings or hints accepted in a sealed operation")
                if payload.instrument is not None and payload.op != "inspect":
                    raise ValueError("Only inspections accept an instrument")
                if (payload.op == "exercise") != (payload.exercise is not None):
                    raise ValueError("Exercise inputs required only for an exercise")
                if (payload.op=="drains") != (payload.settings is not None):
                    raise ValueError("Setup is accepted only before inspection")
                if payload.op in ("exercise","drains"):
                    edit = payload.settings if payload.op=="drains" else payload.exercise
                    if edit.points is None:
                        case = Case(edit.site, edit.clog) if edit.clog else Case(CLEAR, 0)
                    else:
                        if edit.clog!=next((p.clog for p in edit.points if p.site==edit.site),0):
                            raise ValueError("Selection differs from the listed points")
                        case = Case.from_points((p.site,p.clog) for p in edit.points)
                    cells=tuple(sorted((p.site,p.rain) for p in edit.cells))
                    origins=tuple(sorted((p.site,*p.at) for p in edit.cells if p.at is not None))
                    weather=Pulse(edit.rain,edit.centre,cells,origins)
                    if payload.op=="drains" and not case.points:
                        raise ValueError("Select at least one blocked inlet")
                    factory = controller if payload.op == 'drains' else DrainJob
                    job=factory(weather,case,seed=secrets.randbits(64))
                    if payload.op=="drains":
                        blind=None
                    elif blind is None:
                        blind=current
                    current=job
                elif payload.op == "restore":
                    if blind is None:
                        raise ValueError("No suspended blind session")
                    current, blind = blind, None
                elif payload.op == "new":
                    if blind is not None:
                        raise ValueError("Restore the suspended storm first")
                    current = FloodSession(*trial(), quality=payload.quality or "normal")
                elif service and payload.op=="inspect":
                    operations.inspect(current)
                elif service and payload.op=="repair":
                    operations.repair(current)
                elif payload.op == "inspect":
                    current.inspect(payload.instrument)
                elif payload.op == "forecast":
                    current.predict()
                elif payload.op == "preview":
                    current.preview(payload.option)
                elif payload.op == "execute":
                    current.execute(payload.option)
            except ValueError as error:
                raise HTTPException(422, str(error)) from None
            revision += 1
            return snapshot()
