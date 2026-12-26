"""Offline-friendly installation of the locked Python environment for this machine."""
import hashlib
import sys
import platform
import tomllib
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
WHEELS = ROOT / "runtime" / "wheels"
LOCK = tomllib.loads((ROOT / "app/uv.lock").read_text("utf-8"))
def package_info():
    tag = f"cp{sys.version_info.major}{sys.version_info.minor}"
    for p in LOCK["package"]:
        if p["name"] == "blackbox" or (p["name"] == "numpy" and (p["version"] == "2.4.6") != (sys.version_info < (3, 12))):
            continue
        ws = [w for w in p["wheels"] if ("-py3-none-any" in w["url"] or "-py2.py3-none-any" in w["url"] or f"-{tag}-{tag}-win_amd64" in w["url"])]
        if not ws:
            raise ValueError((p["name"], "missing wheel", tag))
        w = ws[0]
        yield WHEELS / w["url"].split("/")[-1], w["url"], w["hash"].split(":")[1]
    # This lightweight WebSocket transport is the one extra server dependency.
    name="websockets-15.0.1-py3-none-any.whl"
    base="https://files.pythonhosted.org/packages/fa/a8/5b41e0da817d64113292ab1f8247140aac61cbf6cfd085d6a0fa77f4984f/"
    yield WHEELS/name, base+name, "f7a866fbc1e97b5c617ee4116daaa09b722101d4a3c170c787450ba409f9736f"

def verify_or_download(item):
    target, url, digest = item
    if not target.is_file() and "--download" in sys.argv:
        assert url.startswith("https://files.pythonhosted.org/packages/")
        subprocess.run(["curl.exe", "-fsSL", "--retry", "2", "--max-time", "150", url, "-o", str(target)], check=True)
    if not target.is_file() or hashlib.sha256(target.read_bytes()).hexdigest() != digest:
        raise ValueError(str(target))
    return str(target)

if __name__=="__main__":
    WHEELS.mkdir(exist_ok=True,parents=True)
    print(platform.python_version(),platform.machine(),flush=True)
    rows=list(package_info())
    if "--list" in sys.argv:
        print([x[0].name for x in rows])
        raise SystemExit()
    with ThreadPoolExecutor(5) as pool:
        wheels=list(pool.map(verify_or_download,rows))
    print(f"Verified {len(wheels)} wheels",flush=True)
    if "--download" not in sys.argv and "--verify" not in sys.argv:
        subprocess.run([sys.executable,"-B","-m","pip","install","--no-index","--no-deps","--no-compile","--disable-pip-version-check",*wheels],check=True)
