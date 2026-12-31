"""One blind observer per case. Only completed partial drainage is extended."""
from eight_metric import Resolved
from seven_release import Controller as Original
from nine_evidence import analyse


class Drainage(Resolved):
    def __init__(self):
        self.diagnosis9 = None
        super().__init__()

    def report(self):
        row = super().report()
        if self.extension is None:
            return row
        if self.pending is not None or self.interrupted:
            raise RuntimeError("Dispatch must already be closed")
        search = row["selection"]["hydraulicSearch"]
        analysis = search["analysis"]
        if self.diagnosis9 is None:
            self.diagnosis9 = analyse(self, analysis)
        # Original evidence, scores, coordinates, itinerary and site list
        # are retained. The V9 estimates travel in the signed selection.
        search["analysis"] = dict(analysis, v9=self.diagnosis9)
        return row


def Controller(mode):
    if mode == "drain":
        return Drainage()
    if mode == "supply":
        return Original("supply")
    raise ValueError("Invalid public network")
