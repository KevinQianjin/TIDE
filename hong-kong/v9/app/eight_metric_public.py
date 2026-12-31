"""Install a versioned HK drainage policy, never a test kit or a private configuration."""
from common import ROOT
import chamber
import eight_public as primary

ENTRY=primary.ENTRY
WORKER='app/eight_metric_worker.py'
EXTRA=(*primary.EXTRA,'app/eight_safe.py','app/eight_metric.py','app/eight_sensitivity.py',
       'app/eight_location.py','data/city/drain_spatial.npz')

def files(selection=False):
    yield from primary.FILES(selection)
    if selection=='seven':
        yield from EXTRA

def source(item,legacy):
    return ROOT/WORKER if item==ENTRY and not legacy else primary.SOURCE(item,legacy)

def verify_entry():
    expected=(ROOT/ENTRY).read_text('utf8').replace('Isolated v7','Isolated v8').replace(
            'from seven_release import Controller','from eight_metric import Controller')
    if (ROOT/WORKER).read_text('utf8').strip()!=expected.strip():
        raise RuntimeError('Observer transport mismatch')

def install():
    verify_entry()
    if chamber.files not in (primary.FILES,files) or chamber.source not in (primary.SOURCE,source):
        raise RuntimeError('Conflicting observer entry point')
    chamber.files=files
    chamber.source=source
    chamber.manifest.cache_clear()
    return chamber.fingerprint(selection='seven')
