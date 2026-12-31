"""A fresh blind inspection of a *verified*, post-intervention simulation.

The opened simulator stays on this side of the boundary. The isolated solver
gets the same public topology and packet stream as on first diagnosis. It
does not receive the work order, prior prediction or pre-repair transcript.
"""

import secrets
from blind_engine import Broker
from challenge_sensor import JudgeDevice, stations
from six_instrument import read_six


class Review:
    def __init__(self, plant, available, layout_seed, noise_pct):
        self.mode = plant.mode
        live = stations(layout_seed, len(plant.pairs), available)
        self.meter = JudgeDevice.from_plant(plant, live, secrets.token_hex(32), noise_pct)
        self.broker = Broker(self.mode, "adaptive", selection="seven")
        self.report = dict(self.broker.report, history=[])
        self.observations = []
        self.decisions = []

    def step(self):
        if self.broker.request is None:
            return self.report
        req = self.broker.request
        index = len(self.observations)
        try:
            values = read_six(self.meter, req, index)
            event = self.broker.submit(values)
            self.observations.append(dict(index=index, request=req, values=values))
            self.decisions.append(event)
            self.report = dict(
                self.broker.report,
                history=[x["result"]["last"] for x in self.decisions if x["valid"]],
            )
            if self.broker.locked:
                if self.broker.readings:
                    from outlook_packet import measurements

                    self.report = measurements(
                        self.mode,
                        "adaptive",
                        self.observations,
                        self.decisions,
                        self.broker.locked["sites"],
                    )
                self.report["reviewProof"] = dict(self.broker.locked["isolation"])
                self.observations.clear()
                self.decisions.clear()
            return self.report
        except BaseException:
            self.close()
            raise

    def close(self):
        self.broker.close()
