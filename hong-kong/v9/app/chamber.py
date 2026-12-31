"""Launch only the blind inference allow-list in a capability-free AppContainer."""

import contextlib
from functools import lru_cache
import hashlib
import json
import queue
import shutil
import threading
from common import ROOT, WORK
import lowbox

# Nothing private, no data generator, hidden seed, web session, or evaluation.
MODULES = """active_observer adaptive_meter city_observer city_meter city_map
city_field common observer protocol route_value bbx/belief bbx/__init__ bbx/contracts
field_search sparse_observer inverse_flow pressure_search rating_rank hydraulic_rank graph_ops
blind_worker station_feed""".split()
SETUP = threading.Lock()
# Keep synthetic QA and live AppContainer identities disjoint.
INSTANCE = ""
COMPACT = (",", ":")


SELECTION_MODULES = (
    "model_worker",
    "model_field",
    "selection",
    "autonomous",
    "field_priority",
    "field_design",
    "drain_design",
    "transfer_rank",
    "expert_policy",
    "field_graph",
    "fused_rank",
    "field_match",
    "precision_gate",
)


SIX_MODULES = (
    "six_worker",
    "six_observer",
    "six_probe",
    "six_field",
    "six_match",
    "six_features",
    "six_rank",
    "six_priority",
)


SEVEN_MODULES = (
    "seven_worker", "seven_observer", "seven_graph", "seven_inverse", "seven_candidates", "seven_release",
)


def files(selection=False):
    if selection == "seven":
        yield "data/v7/drain-guard-policy.npz"
        for name in SEVEN_MODULES:
            yield "app/" + name + ".py"
        for mode in ("drain", "supply"):
            for model in ("graph", "policy"):
                yield "data/v7/" + mode + "-" + model + ".npz"
    if selection in ("six", "seven"):
        for name in SIX_MODULES:
            yield "app/" + name + ".py"
        for asset in (
            "drain-test",
            "drain-witness",
            "supply-attention",
            "drain-attention",
            "supply-stop",
            "drain-stop",
        ):
            yield "data/autonomy/" + asset + ".npz"
    if selection:
        for name in SELECTION_MODULES:
            yield "app/" + name + ".py"
        yield "data/adaptive/supply-eligible.npz"
        yield "data/adaptive/drain-transfer.npz"
        for mode in ("supply", "drain"):
            yield "data/adaptive/" + mode + "-selection.npz"
            yield "data/adaptive/" + mode + "-priority.npz"
            yield "data/adaptive/" + mode + "-policy.npz"
    for path in MODULES:
        yield "app/" + path + ".py"
    for folder in ("python", "lib"):
        for p in sorted((ROOT / "runtime" / folder).rglob("*")):
            if not p.is_file() or p.suffix in (
                ".lib",
                ".pyc",
                ".pdb",
                ".pyi",
                ".h",
                ".c",
                ".cpp",
                ".pyx",
                ".pydx",
                ".pxd",
            ):
                continue
            if folder == "lib" and p.suffix.lower() not in (".py", ".pyd", ".dll"):
                continue
            if any(v in p.parts for v in ("tests", "__pycache__", "_pyinstaller", "include")):
                continue
            yield p.relative_to(ROOT).as_posix()
    for f in ("hydraulic.dll", "influence.dll"):
        yield "runtime/native/" + f
    yield "data/city/projection.json"
    for name in ("supply", "drain"):
        for ext in (".npz", "_survey.npz"):
            yield "data/city/" + name + ext
        for ext in ("-graph.npz", "-gnn.npz"):
            yield "data/adaptive/" + name + ext
    yield "data/adaptive/water-operator.npz"
    yield "data/adaptive/drain-reference.npz"
    yield "data/physics/ratings.npz"


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def source(item, legacy):
    if legacy and item == "app/station_feed.py":
        return ROOT / "app/legacy/station_feed.py"
    return ROOT / item


@lru_cache(maxsize=6)
def manifest(legacy=False, selection=False):
    if legacy and selection:
        raise ValueError("Invalid observer version")
    rows = {}
    for item in files(selection):
        p = source(item, legacy)
        if not p.is_file() or p.is_symlink() or not p.resolve().is_relative_to(ROOT):
            raise ValueError("Invalid inference file")
        rows[item] = digest(p)
    return rows


def fingerprint(legacy=False, selection=False):
    return hashlib.sha256(
        json.dumps(manifest(legacy, selection), sort_keys=True, separators=COMPACT).encode("ascii")
    ).hexdigest()


def build(legacy=False, selection=False):
    with SETUP:
        name = hashlib.sha256(
            (fingerprint(legacy, selection) + str(ROOT) + INSTANCE).encode("utf8")
        ).hexdigest()[:26]
        folder = WORK / "chamber" / name[:10]
        if (
            not folder.resolve().is_relative_to(WORK.resolve())
            or folder.parent.is_symlink()
            or folder.is_symlink()
        ):
            raise RuntimeError("Invalid chamber location")
        if not folder.exists():
            folder.mkdir(parents=True)
        if not any(folder.iterdir()):
            lowbox.grant(folder, name)
        # The probe is non-sensitive. Its parent and the inference tree are siblings.
        canary = folder.parent / "outside-probe"
        if not canary.is_file():
            canary.write_bytes(b"read access must be denied")
        if canary.read_bytes() != b"read access must be denied":
            raise RuntimeError("Invalid canary")
        dest = folder / ".run"
        dest.mkdir(exist_ok=True)
        expected = manifest(legacy, selection)
        existing = set()
        for path in folder.rglob("*"):
            if path.is_symlink() or path.is_junction() or not path.resolve().is_relative_to(folder):
                raise ValueError("Unexpected link in chamber")
            if path.is_file():
                existing.add(path.relative_to(folder).as_posix())
        if existing - expected.keys():
            raise RuntimeError("Unexpected chamber contents")
        for key, h in expected.items():
            file = folder / key
            if key not in existing:
                file.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source(key, legacy), file)
            if digest(file) != h:
                raise RuntimeError("Observer copy mismatch")
        return folder, name


class Session:
    def __init__(self, mode, kind, *, legacy=False, selection=False):
        self.proc = None
        self.events = queue.Queue()
        self.closed = False
        self.exit = None
        folder, name = build(legacy, selection)
        self.repeat = None
        if selection in ("six", "seven") and kind in ("adaptive", "monitor"):
            if kind == "monitor":
                from six_repeat import Repeat

                self.repeat = Repeat(mode)
            kind = selection
        elif selection:
            kind = {"adaptive": "auto", "sparse": "field", "monitor": "monitor"}[kind]
        self.instrument = kind
        self.proc = lowbox.Process(folder, name, mode, kind)
        self.proof = dict(
            self.proc.proof,
            files=len(manifest(legacy, selection)),
            code=fingerprint(legacy, selection),
        )
        self.err = bytearray()

        def receive():
            try:
                for raw in iter(self.proc.stdout.readline, b""):
                    self.events.put(raw)
            finally:
                self.events.put(None)

        def stderr():
            try:
                for line in iter(self.proc.stderr.readline, b""):
                    if len(self.err) < 6000:
                        self.err.extend(line)
            except ValueError, OSError:
                pass

        self.reader = threading.Thread(target=receive, daemon=True)
        self.errors = threading.Thread(target=stderr, daemon=True)
        self.reader.start()
        self.errors.start()
        try:
            self.report = self.recv()
            if self.report.pop("isolation", None) != {
                "outsideDenied": True,
                "writeDenied": True,
                "networkDenied": True,
            }:
                raise RuntimeError("Worker did not pass isolation checks")
            self.proof.update(outsideDenied=True, writeDenied=True, networkDenied=True)
        except BaseException:
            self.close()
            raise

    def recv(self):
        try:
            data = self.events.get(timeout=35)
        except queue.Empty:
            raise TimeoutError("Observer unresponsive") from None
        if data is None:
            self.errors.join(1)
            status = self.proc.wait(1000)
            raise RuntimeError(
                f"Isolated worker exit {status}: " + self.err.decode("utf8", "replace")[-2500:]
            )
        return json.loads(data)

    def step(self, payload):
        if self.repeat is not None:
            if (
                self.closed
                or not payload
                or type(payload) is not list
                or any(type(v) is not int for v in payload)
            ):
                raise ValueError("Repeat expects a non-empty meter packet")
            return self.repeat.advance(self, payload)
        return self.send_measurements(payload)

    def send_measurements(self, payload):
        if self.closed or not self.report.get("pending"):
            raise ValueError("No pending request")
        if not isinstance(payload, list) or not all(type(v) is int for v in payload):
            raise ValueError("Integer measurements only")
        raw = json.dumps(payload, separators=COMPACT).encode("ascii")
        if len(raw) > 16 * 1024 * 1024:
            raise ValueError("Packet too large")
        self.proc.stdin.write(raw + b"\n")
        self.proc.stdin.flush()
        self.report = self.recv()
        if not self.report.get("pending"):
            self.close(strict=True)
        return self.report

    def close(self, strict=False):
        if self.closed:
            return
        self.closed = True
        if not self.proc:
            return
        with contextlib.suppress(OSError):
            self.proc.stdin.close()
        self.exit = self.proc.wait(4000)
        self.proc.close()
        self.proof["profileRemoved"] = self.proc.profile is None
        self.reader.join(1)
        self.errors.join(1)
        if strict and self.exit != 0:
            raise RuntimeError("Observer did not terminate cleanly")
