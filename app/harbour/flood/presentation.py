"""Projection to the public client. Prior to verification: posterior means only."""
from __future__ import annotations
import base64

import numpy as np
from .hydro import D, N
from .terrain import CELL, CLOSED_MARK, DX, DZ, INDEX, NX, NZ, ROAD_MARK, WET_MARK, X, Z


def geometry():
    return dict(nx=NX, nz=NZ, dx=DX, dz=DZ, cells=INDEX.tolist(),
                wet=WET_MARK, affected=ROAD_MARK, closed=CLOSED_MARK)


def render(pipes, surface, weights, frames, step):
    # The mesh stores sparse unsigned millimetres. Calculations and error
    # assessment keep full precision, independent of this transport format.
    t = np.asarray(frames)
    w = weights
    water = np.einsum("tsz,s->tz", surface.depth[t//surface.step], w)
    data = np.rint(water * 1000).clip(0,65535).astype("<u2").tobytes()
    depth = np.einsum("tsn,s->tn", pipes.depths(t), w)
    filled = np.einsum("tsn,s->tn", np.minimum(pipes.depths(t)/D, 1.), w)
    raw = lambda a: np.einsum("tsn,s->tn", a[t], w)
    flow, spill, volume = raw(pipes.flow), raw(pipes.spill), raw(pipes.volume)
    rain = pipes.rain[t]
    input_volume = (np.cumsum(pipes.rain)* pipes.catchment.sum())[t] - pipes.rain[0]*pipes.catchment.sum()
    outlet = np.cumsum(pipes.flow[:,:,10], axis=0)
    output = (outlet[t]-outlet[0]) @ w
    overflow = np.cumsum(pipes.spill.sum(2), axis=0)
    spilled = (overflow[t]-overflow[0]) @ w
    cap0, cap1 = w @ pipes.capacity, w @ pipes.after
    out = []
    for i, sec in enumerate(frames):
        capacity = cap1 if sec > pipes.delay else cap0
        items = [dict(depth=round(float(depth[i,k]),6), ratio=round(float(filled[i,k]),6),
                      flow=round(float(flow[i,k]),7), capacity=round(float(capacity[k]),7),
                      spill=round(float(spill[i,k]),7), stored=round(float(volume[i,k]),6))
                 for k in range(N)]
        hot = int(water[i].argmax())
        out.append(dict(second=sec, rain=float(rain[i]), inflow=float(rain[i]*pipes.catchment.sum()),
                        outflow=float(flow[i,10]), input=float(input_volume[i]), output=float(output[i]),
                        stored=float(volume[i].sum()), spill=float(spill[i].sum()), spilled=float(spilled[i]),
                        maxDepth=float(water[i,hot]), wetArea=float(np.count_nonzero(water[i] >= WET_MARK)*CELL),
                        roadWater=float(water[i].sum()*CELL), hotspot=[float(X[hot]),float(Z[hot])], items=items))
    return dict(step=step, frames=out, depths=base64.b64encode(data).decode("ascii"))


def live(agent):
    return render(agent.bank.pipes, agent.bank.surface, agent.weights, [agent.at], 0)


def timeline(run):
    dt = run.surface.step
    return render(run.pipes, run.surface, run.p, list(range(0, len(run.pipes.rain), dt)), dt)
