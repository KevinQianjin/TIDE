"""Host-only public-tree adapter. Supply still dispatches to seven_release.

Only these additional read-only files enter the isolated installation.
The judging device, configuration, data generators, research, and logs
must never be added. Existing v6 and v7 releases stay byte-identical.
"""
from common import ROOT
import chamber

EXTRA=('app/eight_policy.py','app/eight_graph.py','app/eight_bank.py',
       'app/eight_physics.py','app/eight_posterior.py',
       'data/v8/drain-response.npz','data/v8/drain-sage.npz')
FILES=chamber.files
SOURCE=chamber.source
ENTRY='app/seven_worker.py'
WORKER='app/eight_worker.py'


def public_sources(legacy=False,selection=False):
    keys=list(FILES(selection))
    if selection=='seven':keys.extend(EXTRA)
    return {key:source(key,legacy) for key in keys}

def files(selection=False):
    yield from FILES(selection)
    if selection=='seven':
        yield from EXTRA

def source(item,legacy):
    return ROOT/WORKER if item==ENTRY and not legacy else SOURCE(item,legacy)

def verify_entry():
    expected=(ROOT/ENTRY).read_text('utf8').replace('Isolated v7','Isolated v8').replace(
            'from seven_release import Controller','from eight_policy import Controller')
    if (ROOT/WORKER).read_text('utf8').strip()!=expected.strip():
        raise RuntimeError('Unexpected changes to isolation or input protocol')

def install():
    # Only run at startup, before any broker, lock, fingerprint or session.
    verify_entry()
    if chamber.files is not FILES and chamber.files is not files:
        raise RuntimeError('Conflicting observer entry point')
    chamber.files=files
    chamber.source=source
    chamber.manifest.cache_clear()
    return chamber.fingerprint(selection='seven')
