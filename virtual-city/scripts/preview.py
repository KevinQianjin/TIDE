"""Launch a built development frontend while retaining the source backend/data."""
import argparse
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[1]
DEFAULT_WEB=Path('.work/renderer-preview-async')
sys.path.insert(0,str(ROOT/'app'))


def select_preview(root,requested):
    root=Path(root).resolve()
    work=(root/'.work').resolve()
    web=(root/Path(requested)).resolve()
    if not work.is_relative_to(root) or web==work or not web.is_relative_to(work):
        raise ValueError('Choose a built frontend directory inside virtual-city/.work')
    index=web/'index.html'
    if not index.is_file() or index.is_symlink() or not index.resolve().is_relative_to(web):
        raise ValueError('Preview index.html is missing. Build the preview using docs/RENDERER-STARTUP.md')
    return web


def main(argv=None):
    parser=argparse.ArgumentParser(add_help=False,allow_abbrev=False,
        description='Development frontend selection; ordinary server options follow below.')
    parser.add_argument('--web',type=Path,default=DEFAULT_WEB,
        help='Built preview directory, relative to virtual-city or an absolute path inside its .work')
    options,server_args=parser.parse_known_args(argv)
    help_requested=any(flag in server_args for flag in ('-h','--help'))
    if help_requested:
        parser.print_help()
        web=None
    else:
        try:web=select_preview(ROOT,options.web)
        except ValueError as error:parser.error(str(error))
        print('DEVELOPMENT PREVIEW / 開發預覽 — not a published release',flush=True)
        print(f'Frontend: {web}',flush=True)
    from harbour import server
    saved_web,saved_argv=server.WEB,sys.argv
    try:
        if web is not None:server.WEB=web
        sys.argv=[str(Path(__file__)),*server_args]
        server.main()
    finally:
        server.WEB=saved_web
        sys.argv=saved_argv


if __name__=='__main__':main()
