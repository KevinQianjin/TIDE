"""HK V9 launcher, original UI, judge and supply."""
import sys
from nine_public import install,EXTRA
from nine_default import OBSERVER, USE_PROJECTION

ADAPTER=('app/eight_public.py','app/eight_metric_public.py','app/nine_worker.py',
         'app/nine_public.py','app/nine_replay.py','app/nine_forecast.py','app/nine_default.py')

def prepare():
    code=install()
    import blind_export
    from receipts import require
    import chamber
    require(code==OBSERVER, 'Unexpected V9 observer')
    if USE_PROJECTION:
        import nine_forecast
        nine_forecast.install()
    if getattr(blind_export,'_hk9',None)==code:return code
    original=blind_export.dependencies
    def include(mode,sparse):
        yield from dict.fromkeys([*original(mode,sparse),*EXTRA,*ADAPTER])
    require(blind_export.VERIFY.count('-m blind_verify ')==2)
    blind_export.VERIFY=blind_export.VERIFY.replace('-m blind_verify ','-m nine_replay ')
    blind_export.HELP=blind_export.HELP.replace('-m blind_verify ','-m nine_replay ')
    blind_export.dependencies=include
    blind_export._hk9=code
    require(chamber.fingerprint(selection='seven')==code)
    return code

def main():
    # Relative native solver paths must use the same drive as this installation,
    # including installations reached through Windows directory junctions.
    import os
    from common import ROOT
    os.chdir(ROOT)
    print('TIDE HK V9 | Drainage observer',prepare()[:16],flush=True)
    if len(sys.argv)>1 and sys.argv[1]=='--judge':
        sys.argv.pop(1)
        from judge_bridge import launch
    else:
        from metropolis import launch
    launch()

if __name__=='__main__':main()
