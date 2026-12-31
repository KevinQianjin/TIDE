"""Screen alternative restrictions against every returning drainage witness.

The sparse response bank comes entirely from public physics. Its projection
is a scheduling aid, never a sensor likelihood. Each unique buffered frame
is used once and simultaneous known effects are removed before ranking.
"""

import numpy as np
from drain_design import table
from field_match import innovations


def transfer_match(obs, missing, scale, local):
    ptr, src, data, anchor = table()
    ids, lag, grade, x, _ = obs
    count = ptr[ids + 1] - ptr[ids]
    # Gather sparse columns for stations in the returned panel only.
    idx = np.repeat(ptr[ids] - np.cumsum(count) + count, count) + np.arange(count.sum())
    panel = np.repeat(np.arange(len(ids)), count)
    idx0 = src[idx]
    valid = missing[idx0]
    if not np.any(valid):
        return local
    r = panel[valid]
    sites = idx0[valid]
    slots = np.maximum(0, np.arange(3)[None, :] - lag[r].astype(int)[:, None])
    w = innovations()[0][lag.astype(int)] * grade[:, None, None]
    y = np.einsum("ijk,ikh->ijh", w, x)
    phi = np.einsum("ijk,ikh->ijh", w[r], data[idx[valid, None], slots]) / scale

    def total(a):
        return np.bincount(sites, weights=a, minlength=len(missing))

    energy_j = np.einsum("ijk,ijk->i", phi, phi)
    energy = total(energy_j) + 0.02
    corr = total(np.einsum("ijk,ijk->i", phi, y[r]))
    amplitude = np.clip(corr / energy, 0.0, 1.0 / anchor)
    gain = np.sqrt(np.maximum(0.0, amplitude * (2 * corr - amplitude * energy)))
    # Residual per degree of freedom, weighted by the hypothesis's
    # sensitivity at each station. Isolated noise fits have less support.
    err = y[r] - amplitude[sites, None, None] * phi
    error = total(energy_j * np.einsum("ijk,ijk->i", err, err) / (2.0 * (3 - lag[r]))) / energy
    effective = total(energy_j) ** 2 / np.maximum(1.0e-12, total(energy_j**2))
    info = np.sqrt(energy)
    out = np.column_stack(
        (gain, corr / info, info / anchor, amplitude * anchor, np.sqrt(error), effective)
    )
    # Preserve nonlinear near-source fits where the bounded single-anchor
    # approximation is weaker. The ranker can see both the amplitude and
    # residual shape. Neither result counts as an extra observation.
    wins = local[:, 0] > gain
    out[wins, :4] = local[wins][:, [0, 1, 4, 3]]
    return out
