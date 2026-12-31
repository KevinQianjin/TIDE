"""V9. After dispatch, estimate restricted capacity and explain resolvability.

No simulator, visits, network request, case identifier, dispatch hook, or
answer. The original confirmation posterior, reported levels and coordinates
are immutable. A discrete posterior median targets absolute error. Forecast
levels are separate from the local evidence used to certify a link.
"""
import math
import numpy as np

from city_observer import PRIOR
from eight_posterior import GRID, MASS, Factor, nll, normalise
from nine_contrast import competing
from protocol import LOCAL_SIGMA
from seven_inverse import components
from six_probe import response


def one_visit(scale, noise):
    """Nominal lower bound on passing the existing *one* mobile proof.

    Given a true grid level j, its own likelihood term alone can establish
    posterior odds >= 999 against healthy. Require the independent contrast
    and a valid residual as well. Use a union bound, including 0.1-mm
    quantisation, so differently directed tests need not be independent.
    Conditional on fitted noise being correct, standard independent errors
    and an unsaturated visit. Used only to price an advisory action.
    """
    signal = response(scale, GRID*100., 4) / (noise * LOCAL_SIGMA)
    strength = np.linalg.norm(signal, axis=1)
    if not np.all(strength > 0.):
        raise ValueError("Invalid local sensitivity")
    bias = .05 * math.sqrt(3.) / (noise * LOCAL_SIGMA)
    cutoff = np.log(999.*PRIOR[0]/PRIOR[1:]) / strength - strength*.5 + bias
    veto = 4.75 - (signal @ (signal[0]/strength[0])) + bias
    cdf = lambda z: .5*math.erfc(-float(z)/math.sqrt(2.))
    invalid = 6.*cdf(-(math.sqrt(87.) - bias)/math.sqrt(3.))
    return np.array([max(0., 1.-cdf(x)-cdf(z)-invalid) for x,z in zip(cutoff,veto)])


def quantiles(w):
    if (w.shape != (100,) or not np.isfinite(w).all() or np.any(w < 0.)
            or abs(float(w.sum())-1.) > 1.e-7):
        raise ValueError("Invalid conditional distribution")
    return np.minimum(100, np.searchsorted(np.cumsum(w), [.05,.5,.95])+1).tolist()


def log_readout(f, j=0):
    """Likelihood on the 100 public levels using the simultaneous hydraulic fit.

    f.B removes repeated buffered epochs and whitens the temporal covariance.
    nll integrates out shared calibration drift separately in each channel.
    Exclude negligible columns but do not pretend they are negative evidence.
    """
    t = f.t[j]
    amp = GRID/(1.-GRID*f.k[j,j])
    valid = np.sum(t*t, axis=-1)*amp[-1]**2 > 1.e-14
    if not valid.any():
        return np.zeros(100)
    result = np.zeros(100)
    obs = f.y[valid]
    null = f.origin[valid]
    pulse = t[valid]
    for start in range(0, len(obs), 64):
        k = slice(start, start+64)
        pred = null[k][None] + amp[:,None,None]*pulse[k][None]
        result -= .5*nll(obs[k][None], pred).sum(axis=1)
    if not np.isfinite(result).all():
        raise ValueError("Invalid measurement likelihood")
    return result-result.max()


def combine(local, ll):
    """Return a conservative field-conditioned discrete distribution.

    Drop field conditioning when the two independent 90% evidence ranges
    are disjoint. Keep the median within the original local interval. This
    safeguard concerns estimation only; original vetoes are never touched.
    """
    a, b, c = quantiles(local)
    field = normalise(ll)[1]
    x, _, z = quantiles(field)
    if c < x or z < a or ll.min() >= -1.e-9:
        return local, False
    # Weight the field likelihood by the existing local posterior ONCE.
    out = normalise(ll+np.log(np.maximum(local, 1.e-300)))[1]
    if not a <= quantiles(out)[1] <= c:
        return local, False
    return out, True


class Evidence:
    def __init__(self, policy):
        if policy.pending or policy.interrupted or policy.mode != "drain" or not policy.use_pulse:
            raise ValueError("Explanations require a completed drainage trace")
        self.policy = policy
        p = policy.field.proposal
        self.obs = p.obs
        self.ref = p.reference if hasattr(p, "reference") else p.ref
        self.noise = float(policy.base.factor)
        self.known = policy.supported()
        self.g = components()
        self.rows = self.g[self.obs[0]]

    def field(self, i):
        where = np.flatnonzero(self.rows == self.g[i])
        if not len(where):
            return np.zeros(100), 0, 0
        known = {k:v for k,v in self.known.items() if k != i and self.g[k] == self.g[i]}
        f = Factor(self.ref, self.obs, where, [i], known, self.noise)
        return log_readout(f), len(where), len(known)

    def severity(self, i):
        cell = self.policy.mobile[i]
        rec = cell.record
        if (cell.verdict != "confirmed" or rec["p"] < .999 or rec["z"] < 4.75
                or i not in self.known or self.policy.selector.live[i] or not cell.count):
            raise ValueError("A direct local confirmation is required")
        local = cell.posterior.posterior()[1:]
        local = local/local.sum()
        lo, mid, hi = quantiles(local)
        if (lo,hi) != (rec["lo"],rec["hi"]) or abs(rec["mu"]-float(local @ (GRID*100.))) > .005001:
            raise ValueError("Local evidence mismatch")
        ll, size, known = self.field(i)
        refined, used = combine(local,ll)
        a, b, c = quantiles(refined)
        return dict(link=int(i), measured=rec["mu"], localMedian=mid,
                    interval=[a,c], estimate=b, conditionalMean=round(float(refined @ (100.*GRID)), 4),
                    fieldUsed=used, paidRows=size, conditionedOn=known)

    def extract(self, analysis):
        advisory = analysis["alternatives"]
        test = competing(self.policy, advisory, self.noise)
        by_site = {r["link"]:r for r in advisory}
        for r in test["candidates"]:
            i = r["link"]
            ll, size, _ = self.field(i)
            p = normalise(ll+np.log(MASS))[1]
            if size != r["paidRows"]:
                raise RuntimeError("Unexpected sensor change")
            q = float(p @ one_visit(self.policy.base.scale[i], self.noise))
            # Approximation only: the V8 marginal includes some joint
            # alternatives, while power is conditional on one residual site.
            r.update(conditionalPass=round(q,8),
                     projectedYield=round(q*by_site[i]["physical"],10))
        ordered = sorted(test["candidates"],key=lambda r:(-r["projectedYield"],r["link"]))
        fits = [self.severity(i) for i in sorted(self.policy.mobile)
                if self.policy.mobile[i].verdict == "confirmed"]
        return dict(version=9, scope="locked-forecast-and-analysis",
                    severity=fits, contrast=test,
                    priority=[r["link"] for r in ordered], additionalReadings=0)


def analyse(policy, analysis):
    return Evidence(policy).extract(analysis)
