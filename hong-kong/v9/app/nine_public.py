"""Install a versioned HK drainage policy, never a test kit or a private configuration."""
from common import ROOT
import chamber
import eight_public as primary
import eight_metric_public as retained

ENTRY=primary.ENTRY
WORKER='app/nine_worker.py'
EXTRA=(*retained.EXTRA, 'app/nine_observer.py', 'app/nine_contrast.py', 'app/nine_evidence.py')

def files(selection=False):
    yield from primary.FILES(selection)
    if selection=='seven':
        yield from EXTRA

def source(item,legacy):
    return ROOT/WORKER if item==ENTRY and not legacy else primary.SOURCE(item,legacy)

def verify_entry():
    expected=(ROOT/ENTRY).read_text('utf8').replace('Isolated v7','Isolated v9').replace(
            'from seven_release import Controller','from nine_observer import Controller')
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
