"""One local Chromium window with a high-performance D3D11 preference."""
from __future__ import annotations
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import urlparse
import webbrowser

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / ".work" / "renderer"
BROWSERS = (
    Path(os.getenv("ProgramFiles", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
    Path(os.getenv("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
    Path(os.getenv("ProgramFiles", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
)
PREFERENCE = ["--force_high_performance_gpu", "--use-angle=d3d11"]
QUIET = ["--no-first-run", "--no-default-browser-check", "--disable-extensions",
         "--disable-background-networking", "--disable-sync", "--disable-breakpad",
         "--disable-component-update", "--disable-domain-reliability", "--no-pings",
         "--disable-features=Translate,MediaRouter,OptimizationHints,AutofillServerCommunication"]


class GpuWindow:
    def __init__(self):
        self.executable = next((p for p in BROWSERS if p.is_file()), None)
        if self.executable is None:
            raise SystemExit("Chrome or Edge required. 請改用 START.bat 啟動預設瀏覽器。")
        if not PROFILE.resolve().is_relative_to(ROOT):
            raise SystemExit("Invalid application profile path.")
        PROFILE.mkdir(parents=True, exist_ok=True)

    def args(self, folder):
        return [str(self.executable), *PREFERENCE, *QUIET,
                "--user-data-dir=" + str(folder), "--disk-cache-dir=" + str(folder / "cache")]

    def open(self, url, new=0, autoraise=True):
        where = urlparse(url)
        if where.scheme != "http" or where.hostname != "127.0.0.1" or not where.port:
            return False
        print("RTX · 高效能視窗 / High-performance window", flush=True)
        subprocess.Popen([*self.args(PROFILE / "city"), "--app=" + url,
                          "--start-maximized"], cwd=ROOT, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    def check(self):
        # Read the actual device from the same WebGL2 configuration used
        # by the city. This adapter-only test never loads a remote site.
        import tempfile
        import re
        with tempfile.TemporaryDirectory(dir=PROFILE, prefix="adapter-", ignore_cleanup_errors=True) as base:
            d = Path(base)
            test = d / "device.html"
            test.write_text("""<!doctype html><meta charset="utf-8"><body><script>
let g=document.createElement('canvas').getContext('webgl2',{powerPreference:'high-performance'})
let d=g&&g.getExtension('WEBGL_debug_renderer_info')
document.body.textContent=d?g.getParameter(d.UNMASKED_RENDERER_WEBGL):'No adapter details'
</script>""", encoding="utf-8")
            proc = subprocess.run([*self.args(d / "sandbox"), "--headless", "--dump-dom", test.as_uri()],
                                  cwd=ROOT, stdin=subprocess.DEVNULL, capture_output=True, text=True,
                                  encoding="utf-8", errors="replace", timeout=55,
                                  creationflags=subprocess.CREATE_NO_WINDOW)
            rendered = re.search(r"<body>([^<]+)", proc.stdout)
            if proc.returncode or not rendered:
                raise SystemExit("GPU check failed.")
            print("WebGL 2   " + rendered.group(1), flush=True)
            if "RTX" not in rendered.group(1):
                print("RTX not confirmed. 系統為此瀏覽器選用了其他顯示卡或限制了讀取。")


if __name__ == "__main__":
    device = GpuWindow()
    if "--check" in sys.argv:
        device.check()
    webbrowser.register("black-box-rtx", None, device, preferred=True)
    sys.path.insert(0, str(ROOT / "app"))
    from harbour.server import main
    main()
