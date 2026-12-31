"""Stress two one-sided screening tests. Single decisions, not whole trials.
These draws are independent of the city benchmark and cannot train the policy.
"""

from training_runtime import ROOT, acceleration
import json
import math
import time
import numpy as np
from adaptive_meter import norms, CERT_Z, SCREEN_Z, CLOSED, OPEN
from city_meter import design
from protocol import TIMES, LOCAL_SIGMA, PAIRED_SIGMA


def challenge():
    t, board = acceleration()
    size = 65536
    runs = 256
    start = time.monotonic()
    seed = 43789001
    t.manual_seed(seed)

    def put(x):
        return t.as_tensor(np.array(x), device="cuda", dtype=t.float64)

    def column(v):
        return (t.sqrt(1 + 32 * v) - 1) * 62.5

    def noisy(x, s):
        return t.round(10 * (x + s * t.randn_like(x))) * 0.1

    def unit(x):
        return x / t.linalg.vector_norm(x, dim=-1)[:, None]

    def proj(x, axis):
        return (x * axis).sum(-1)

    def bound(count, n):
        z = 1.959963985
        p = count / n
        return (p + z * z / (2 * n) + z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (
            1 + z * z / n
        )

    duration = put(TIMES * 0.0025)
    report = dict(
        board=board,
        seed=seed,
        guard=SCREEN_Z,
        certificate=CERT_Z,
        duty=[CLOSED, OPEN],
        protocol="1% singleton first pass + 1% neighbour of uniformly strong 1..100% partner, no conditioning on posterior. No use in training or city grading.",
        runs=[],
    )
    for mode in ("supply", "drain"):
        pairs, coeff, scale, _ = design(mode)
        side, floor, _, _ = norms(mode)
        channel, cutoff = put(side), put(floor)
        valid = int((pairs[:, 1] >= 0).sum())
        assert pairs[:valid].min() >= 0
        sig = put(scale[pairs])
        base = put(coeff[:, :, 0])
        t.arange(101, device="cuda", dtype=t.float64)
        counts = t.zeros(4, dtype=t.long, device="cuda")
        for r in range(runs):
            k = t.randint(valid, (size,), device="cuda")
            u = t.randint(2, (size,), device="cuda")
            a, b = sig[k, u], sig[k, 1 - u]
            truth = t.randint(1, 101, (size,), device="cuda")
            y = noisy(column(base[k, 1 - u]), PAIRED_SIGMA) / PAIRED_SIGMA
            weak = proj(channel[k], y) < cutoff[k]
            skip = weak & (t.linalg.vector_norm(t.relu(y), dim=-1) < 2.03)
            ref = column(a[:, None] * duration)
            direction = unit(ref)
            visit = noisy(column((a * truth)[:, None] * duration), LOCAL_SIGMA)
            boundary = proj(visit - 0.05, direction) - CERT_Z * LOCAL_SIGMA
            lo = t.zeros_like(truth)
            hi = lo + 100
            for _ in range(7):
                pivot = (lo + hi) // 2
                less = proj(column((a * pivot)[:, None] * duration), direction) < boundary
                hi = t.where(less, hi, pivot)
                lo = t.where(less, pivot + 1, lo)
            gate = noisy(column((CLOSED * a * truth + OPEN * b)[:, None] * duration), PAIRED_SIGMA)
            minimum = column((CLOSED * a * lo + OPEN * b)[:, None] * duration)
            pass_zero = proj(minimum - gate - 0.05, unit(minimum)) >= CERT_Z * PAIRED_SIGMA
            counts += t.stack([weak.sum(), skip.sum(), (lo > truth).sum(), pass_zero.sum()])
        count = size * runs
        vals = counts.tolist()
        res = dict(
            mode=mode,
            decisions=count,
            projectionMiss=vals[0],
            screenMiss=vals[1],
            falseLowerBound=vals[2],
            falseCertificate=vals[3],
            screenUpper95=bound(vals[1], count),
            certificateUpper95=bound(vals[3], count),
        )
        report["runs"].append(res)
        print(res, flush=True)
    report["seconds"] = time.monotonic() - start
    (ROOT / "reports/adaptive/guard-challenge.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["board"], report["seconds"], flush=True)


if __name__ == "__main__":
    challenge()
