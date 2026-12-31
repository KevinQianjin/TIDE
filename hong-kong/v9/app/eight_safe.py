"""V8-S. Preserve every inspection and every direct proof.

A post-inspection fit can refine coordinates along a confirmed drainage
reach. No acquisition score, remote reading or prior creates a confirmation.
"""
from seven_release import Controller as Incumbent
from eight_location import resolve
from eight_sensitivity import describe

METHOD='mixed'


class Protected(Incumbent):
    def __init__(self):
        self.extension=None
        super().__init__('drain')

    def accept(self,packet):
        row=super().accept(packet)
        # All dispatch, repeat, budget and veto logic has finished before
        # either the location estimator or the hydraulic analysis can run.
        if (self.pending is None and not self.interrupted and self.use_pulse
                and self.field is not None and row.get('unknown')):
            if self.extension is not None:raise RuntimeError('Already locked')
            fitted={}
            for entry in row['evidence']:
                if (entry['i'] in row['points'] and entry.get('visits') and
                        entry.get('positive') and entry.get('point')):
                    fitted[entry['i']]=(entry['point'],resolve(entry,self.base.factor,METHOD))
            self.extension=(fitted,describe(self))
            return self.report()
        return row

    def report(self):
        row=super().report()
        if self.extension is None:return row
        if self.pending or self.interrupted:raise RuntimeError('Unexpected later work')
        fitted,analysis=self.extension
        if analysis['unresolved']!=row['selection']['blindLinks']:
            raise ValueError('Mismatched unverified coverage')
        # Preserve the original free-space coordinate for the signed record.
        audit=[[int(k),old] for k,(old,_) in sorted(fitted.items())]
        row['selection']['hydraulicSearch']=dict(revision=8,route='S',terminal=None,
               raw=audit,estimator=METHOD,analysis=analysis)
        row['evidence']=[dict(e,point=fitted[e['i']][1]) if e['i'] in fitted else e
                         for e in row['evidence']]
        return row


def Controller(mode):
    if mode=='drain':return Protected()
    if mode=='supply':return Incumbent('supply')
    raise ValueError('Invalid network')
