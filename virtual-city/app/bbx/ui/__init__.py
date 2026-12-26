"""Local replay or a single live judge board."""

from pathlib import Path
from threading import Lock
from typing import Literal

import numpy as np
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, ConfigDict

from ..belief import ExactBelief, complete_counterfactual, predict_counterfactual
from ..changes import make_change
from ..contracts import EpisodeTrace, Observation, Probe, ProbeSpace, SensorConfig
from ..family import enumerate_family
from ..loop import SharedEIG, _candidate_belief, run_episode
from ..sim import BoardSimulator
from ..metrics import change_latency
from .stage import comparison, decorate
from . import extras


class Layout(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    peg: int
    wall: int
    friction: int


class ProbeChoice(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    entry: int
    angle: float
    speed: float


class PhoneReading(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    exit_x: float
    exit_speed: float
    flight_time: float
    timeout: bool = False


class PhoneReveal(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    world_index: int


def reveal_meta(trace, family, truth):
    """Judge-only summary. A position is resolved at 90% support for its MAP state."""
    extension = trace.meta.get("extra_record")
    row = extension["after"] if extension else trace.meta["posteriors"][-1]
    best = family[int(max(row, key=row.get))]
    support_threshold = 0.9
    disagreement = {}
    for index, weight in row.items():
        # Count each disputed position once, including object versus empty.
        differences = set(best.features).symmetric_difference(family[int(index)].features)
        for slot in {feature.slot for feature in differences}:
            disagreement[slot] = disagreement.get(slot, 0.0) + weight
    records = trace.meta["counterfactuals"]
    errors = [r["mean"][0] - r["actual"][0] for r in records]
    return {
        "inferred": best.to_dict(),
        "results": comparison(),
        "recovery": change_latency(trace)["recovered_after"],
        "structural_accuracy": len(set(best.features) & set(truth.features)) / len(truth.features),
        "unresolved": sorted(i for i, p in disagreement.items() if 1 - p < support_threshold),
        "support_threshold": support_threshold,
        "probes_used": len(trace.steps),
        **({"extension": extension} if extension else {}),
        "counterfactual_count": len(records),
        "exit_rmse": float(np.sqrt(np.mean(np.square(errors)))) if errors else None,
    }


def challenge_prediction(trace, grid):
    """Freeze the agent's guess and confidence without consulting the truth."""
    row = trace.meta["posteriors"][-1]
    best = int(max(row, key=row.get))
    members = np.flatnonzero(np.all(np.abs(grid - grid[best]) <= 1e-6, axis=(1, 2)))
    return {"candidate_index": best, "map_probability": row[str(best)],
            "class_probability": float(sum(row.get(str(i), 0.) for i in members)),
            "class_size": len(members)}


def challenge_result(prediction, truth_index, grid):
    """An equivalent guess counts as correct; exact layout is reported separately."""
    best = prediction["candidate_index"]
    correct = bool(np.all(np.abs(grid[best] - grid[truth_index]) <= 1e-6))
    return {"fooled": not correct, "class_correct": correct,
            "exact_layout": best == truth_index, "truth_index": truth_index}


def create_app(trace: EpisodeTrace | None = None, *, seed: int = 0, budget: int = 6) -> FastAPI:
    app = FastAPI(openapi_url=None)
    payload = trace.to_json() if trace is not None else "null"

    @app.get("/")
    def index():
        return FileResponse(Path(__file__).with_name("index.html"))

    @app.get("/assets/{name}")
    def asset(name: str):
        if name not in {"locale.js", "box3d.js", "three.module.js", "three.core.js"}:
            raise HTTPException(404, "Unknown UI asset")
        return FileResponse(Path(__file__).with_name(name), media_type="text/javascript")

    @app.get("/trace")
    def episode():
        return Response(payload, media_type="application/json", headers={"Cache-Control": "no-store"})

    if trace is not None:
        return app

    sim = BoardSimulator()
    family = enumerate_family()
    layouts = {frozenset((f.kind, f.slot) for f in w.features): w for w in family}
    probes = ProbeSpace().probes()
    grid = sim.simulate_grid(family, probes)
    prior = _candidate_belief(grid, probes)
    selector = SharedEIG(prior)
    # Warm only the public, uniform-prior decision before the judge starts.
    selector.select(prior, probes, SensorConfig(), prior.predictor)
    lock = Lock()
    hidden = None
    current = None
    revealed = False
    revision = 0

    # The phone selects a public-family row in its own browser. The server never
    # receives that row until reveal; it sees only the readings submitted below.
    phone_revision = 0
    phone_belief = prior
    phone_steps = []
    phone_next = None
    phone_truth = None
    phone_rng = np.random.default_rng(seed)
    phone_sensor = SensorConfig()

    @app.get("/phone")
    def phone_page():
        return FileResponse(Path(__file__).with_name("phone.html"))

    @app.get("/projector")
    def projector_page():
        return FileResponse(Path(__file__).with_name("projector.html"))

    @app.get("/phone/catalog")
    def phone_catalog():
        # This is the complete public family, never the judge's selected row.
        return {
            "worlds": [{feature.kind: feature.slot for feature in world.features} for world in family],
            "predictions": grid.tolist(),
            "probes": [probe.to_dict() for probe in probes],
            "rows": sim.board.rows,
            "cols": sim.board.cols,
            "budget": budget,
        }

    def phone_snapshot():
        result = {
            "sealed": phone_truth is None and (phone_next is not None or bool(phone_steps)),
            "revision": phone_revision,
            "steps": list(phone_steps),
            "next_probe": phone_next.to_dict() if phone_next is not None else None,
            "budget": budget,
        }
        if phone_truth is not None:
            result["truth"] = phone_truth.to_dict()
        return result

    @app.get("/phone/state")
    def phone_state():
        with lock:
            return phone_snapshot()

    @app.post("/phone/seal")
    def phone_seal():
        nonlocal phone_revision, phone_belief, phone_steps, phone_next, phone_truth, phone_rng
        with lock:
            phone_revision += 1
            phone_belief = prior
            phone_steps = []
            phone_truth = None
            phone_rng = np.random.default_rng((seed, phone_revision))
            phone_next = selector.select(prior, probes, phone_sensor, prior.predictor).probe
            return phone_snapshot()

    @app.post("/phone/reading")
    def phone_reading(reading: PhoneReading, expected: int):
        nonlocal phone_belief, phone_next
        with lock:
            if expected != phone_revision or phone_next is None or phone_truth is not None:
                raise HTTPException(409, "No active phone probe.")
            if reading.timeout:
                if reading.exit_x != -1.0 or reading.exit_speed != 0.0:
                    raise HTTPException(422, "Invalid timeout encoding.")
            elif not (0 <= reading.exit_x <= sim.board.width and reading.exit_speed >= 0):
                raise HTTPException(422, "Reading outside the board or speed range.")
            if reading.flight_time <= 0:
                raise HTTPException(422, "Flight time must be positive.")
            raw = Observation(**reading.model_dump())
            observed = phone_sensor.corrupt(raw, sim.board, phone_rng)
            probe = phone_next
            phone_belief = phone_belief.update(probe, observed, phone_sensor)
            phone_steps.append({"probe": probe.to_dict(), "observation": observed.to_dict()})
            phone_next = (
                selector.select(phone_belief, probes, phone_sensor, phone_belief.predictor).probe
                if len(phone_steps) < budget else None
            )
            return phone_snapshot()

    @app.post("/phone/reveal")
    def phone_reveal(choice: PhoneReveal, expected: int):
        nonlocal phone_truth, phone_next
        with lock:
            if phone_truth is not None:
                raise HTTPException(409, "Box already revealed.")
            if expected != phone_revision or not (phone_next is not None or phone_steps):
                raise HTTPException(409, "No matching phone session.")
            if not 0 <= choice.world_index < len(family):
                raise HTTPException(422, "Unknown public-family row.")
            phone_next = None
            phone_truth = family[choice.world_index]
            return phone_snapshot()

    @app.get("/world")
    def status():
        return {"sealed": hidden is not None, "revision": revision,
                "rows": sim.board.rows, "cols": sim.board.cols, "budget": budget}

    @app.post("/world")
    def seal(layout: Layout, mode: Literal["explore", "beat_ai"] = "explore"):
        nonlocal hidden, payload, revision, current, revealed
        world = layouts.get(frozenset(layout.model_dump().items()))
        if world is None:
            raise HTTPException(422, "Choose distinct positions on the board.")
        with lock:
            result = run_episode(world, sim, selector, family=family, prior=prior,
                                 seed=seed, budget=budget, scenario="all")
            revision += 1
            result.meta["revision"] = revision
            if mode == "beat_ai":
                result.meta["challenge"] = {
                    "mode": mode, "budget": budget,
                    "prediction": challenge_prediction(result, grid),
                }
            decorate(result, sim, family, prior, probes)
            used = {s.probe for s in result.steps}
            used.update(Probe.from_dict(r["probe"]) for r in result.meta["counterfactuals"])
            result.meta["available_probes"] = [p.to_dict() for p in probes if p not in used]
            payload = result.to_json()
            current = result
            hidden = world
            revealed = False
            return status()

    def check_revision(expected):
        if current is None or expected != revision or revealed:
            raise HTTPException(409, "No matching sealed episode.")

    @app.post("/change")
    def change(expected: int):
        """Replay the same seeded prefix, then inject the judge's switch."""
        nonlocal hidden, current, payload, revision
        with lock:
            check_revision(expected)
            if "challenge" in current.meta:
                raise HTTPException(409, "Challenge boards stay fixed. Reveal or build another.")
            if current.changed_at is not None or any(k in current.meta for k in ("pending", "extra_pending", "extra_record")):
                raise HTTPException(409, "Finish the prediction or start a new board.")
            event = make_change(hidden, budget, np.random.default_rng(3))
            result = run_episode(hidden, sim, selector, family=family, prior=prior,
                                 seed=seed, budget=budget+4, scenario="all", change=event)
            if result.steps[:budget] != current.steps:
                raise HTTPException(409, "The sealed prefix could not be reproduced.")
            decorate(result, sim, family, prior, probes)
            result.meta["revision"] = revision + 1
            result.meta["available_probes"] = []
            result.meta["before_change"] = current.meta["counterfactuals"]
            payload = result.to_json()
            revision += 1
            current, hidden = result, event.world_after
            return status()

    @app.post("/predict")
    def predict(choice: ProbeChoice, expected: int):
        nonlocal payload
        with lock:
            check_revision(expected)
            meta = current.meta
            if "challenge" in meta:
                raise HTTPException(409, "The challenge prediction is final. Reveal the result.")
            if any(k in meta for k in ("pending", "extra_pending", "extra_record")) or choice.model_dump() not in meta["available_probes"]:
                raise HTTPException(409, "Choose an unused probe after finishing the last one.")
            row = meta["posteriors"][-1]
            belief = ExactBelief([prior.worlds[int(i)] for i in row], prior.predictor,
                                 np.log(list(row.values())))
            probe = Probe.from_dict(choice.model_dump())
            meta["pending"] = predict_counterfactual(belief, probe, prior.predictor)
            payload = current.to_json()
            return meta["pending"]

    @app.post("/run")
    def run(expected: int):
        nonlocal payload
        with lock:
            check_revision(expected)
            meta = current.meta
            prediction = meta.get("pending")
            if prediction is None:
                raise HTTPException(409, "Commit a prediction first.")
            probe = Probe.from_dict(prediction["probe"])
            record = complete_counterfactual(prediction, sim.run(hidden, probe))
            record["error"] = [a - m for a, m in zip(record["actual"], record["mean"], strict=True)]
            meta["counterfactuals"].append(record)
            meta["available_probes"].remove(prediction["probe"])
            del meta["pending"]
            payload = current.to_json()
            return record

    @app.post("/predict-extra")
    def predict_extra(expected: int, choice: int = 0):
        """Commit an advised off-menu measurement, without querying the selected board."""
        nonlocal payload
        with lock:
            check_revision(expected)
            meta = current.meta
            options = meta.get("ambiguity", {}).get("advice", [])
            if (current.changed_at is not None or not 0 <= choice < len(options) or
                    any(k in meta for k in ("challenge", "pending", "extra_pending", "extra_record"))):
                raise HTTPException(409, "Extra sensor unavailable.")
            option = options[choice]
            probe = extras.advice_probe(probes, option["where"])
            meta["extra_pending"] = extras.forecast(sim, family, meta, probe, option)
            payload = current.to_json()
            return meta["extra_pending"]

    @app.post("/run-extra")
    def run_extra(expected: int):
        nonlocal payload
        with lock:
            check_revision(expected)
            meta = current.meta
            if "extra_pending" not in meta:
                raise HTTPException(409, "Choose an extra sensor first.")
            probe = Probe.from_dict(meta["extra_pending"]["probe"])
            sensor = SensorConfig()
            rng = np.random.default_rng((seed, 45017))
            obs = sensor.corrupt(sim.run(hidden, probe), sim.board, rng)
            record = extras.update(sim, family, meta, probe, obs)
            meta["extra_record"] = record
            del meta["extra_pending"]
            payload = current.to_json()
            return record

    @app.get("/reveal")
    def reveal(response: Response, expected: int | None = None):
        nonlocal payload, revealed
        with lock:
            if hidden is None or (expected is not None and expected != revision):
                raise HTTPException(409, "No matching sealed episode.")
            if "pending" in current.meta or "extra_pending" in current.meta:
                raise HTTPException(409, "Finish the prediction or start a new board.")
            revealed = True
            response.headers["Cache-Control"] = "no-store"
            result = hidden.to_dict()
            if "challenge" in current.meta:
                challenge = current.meta["challenge"]
                challenge["result"] = challenge_result(challenge["prediction"], family.index(hidden), grid)
                payload = current.to_json()
            if expected is not None:
                result["meta"] = reveal_meta(current, family, hidden)
                if "challenge" in current.meta:
                    result["meta"]["challenge"] = current.meta["challenge"]
                result["geometry"] = {"cols": sim.board.cols, "rows": sim.board.rows}
            return result

    return app
