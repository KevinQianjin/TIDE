"""Single on-screen protocol shared by both types of sealed service.

These functions run in the simulator, under the existing HTTP room lock.
Only the local decision process may choose a meter. The client authorizes
one visit or one post-decision action. Neither operation accepts a site.
"""
from __future__ import annotations
from .supply import SupplyJob
from .flood.dispatch import DrainJob

Service = SupplyJob | DrainJob


def progress(job: Service):
    if isinstance(job,SupplyJob):
        return len(job.records),job.recommend is not None,job.result is not None
    return job.report["count"],job.pending is not None,job.validation is not None


def phase(job: Service):
    _,pending,checked=progress(job)
    return "verified" if checked else "checking" if pending else "located"


def inspect(job: Service):
    count,pending,verified=progress(job)
    if not pending or verified or job.channel.closed:
        raise ValueError("No further inspection requested")
    if isinstance(job,SupplyJob):
        job.commit(job.recommend["probe"])
        job.run()
    else:
        job.inspect()
        if job.pending is None:
            # The final measured response includes the proposal. No further
            # user command or time advance is needed to obtain a forecast.
            job.predict()
            job.preview(job.forecast.choice)
    n,more,done=progress(job)
    if n!=count+1 or done or job.channel.closed==more:
        raise RuntimeError("Unexpected inspection transition")


def repair(job: Service):
    if phase(job)!="located" or not job.channel.closed:
        raise ValueError("Wait for the final decision before confirming service")
    count=progress(job)[0]
    if isinstance(job,SupplyJob):
        job.repair()
    else:
        job.execute(job.selected)
    if phase(job)!="verified" or progress(job)[0]!=count:
        raise RuntimeError("Verification must not alter the decision record")
