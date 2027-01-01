"""Compare saved Virtual City JSON reports without changing either input."""
import argparse
from decimal import Decimal, InvalidOperation
from itertools import zip_longest
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parents[1]
MISSING = object()

# The same filename can mean different things in different checks. For
# example, visual-speed accepts a user-supplied tag. Only compare known
# producers with the release, and require both traffic tables together.
ARCHIVES = {
    "storm.mjs": {"drainage.json"},
    "weather-motion.mjs": {"weather-motion.json"},
    "motion.mjs": {"motion.json"},
    "flood-motion.mjs": {"flood-traffic.json", "supply-traffic.json"},
    "flood.mjs": {"forecast.json"},
    "parity.mjs": {"parity.json"},
    "scene-flow.mjs": {"scene-flow.json"},
    "operations.mjs": {"operations.json", "operations-en.json"},
    "operations-en.mjs": {"operations-en.json"},
    "record.mjs": {"service-en.json", "service-zh-Hant.json", "flood-en.json", "flood-zh-Hant.json"},
}
PAIRED = {"flood-motion.mjs": ARCHIVES["flood-motion.mjs"], "navigation.mjs": {"navigation.json", "browser.json"}}


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def invalid_number(token):
    raise ValueError(f"invalid JSON number {token}")


def read_json(path, *, metadata=False):
    if not path.is_file() or path.resolve() != path:
        raise ValueError(f"Missing or redirected file: {path.name}")
    data = path.read_bytes()
    try:
        value = json.loads(data, object_pairs_hook=unique_keys, parse_constant=invalid_number,
                           parse_float=Decimal, parse_int=int if metadata else Decimal)
    except (ValueError, InvalidOperation, RecursionError) as exc:
        raise ValueError(f"{path.name}: {exc}") from exc
    return data, value


def require_success(folder):
    path = folder / "outcome.json"
    if not path.exists():
        raise ValueError(f"{folder.name}: unverified (unfinished or older run). Wait for completion or rerun the check.")
    _, outcome = read_json(path, metadata=True)
    if isinstance(outcome, dict):
        status, code = outcome.get("status"), outcome.get("exitCode")
        if status == "passed" and type(code) is int and code == 0:
            return
        if status in ("failed", "timeout", "interrupted", "runner-error"):
            detail = f" (exit {code})" if type(code) is int else ""
            raise ValueError(f"{folder.name}: {status}{detail}")
    raise ValueError(f"{folder.name}: invalid outcome.json")


def metadata(folder):
    _, info = read_json(folder / "run.json", metadata=True)
    if not isinstance(info, dict) or not all(isinstance(info.get(k), str) and info[k] for k in ("script", "node")):
        raise ValueError(f"{folder.name}: invalid run.json")
    result = {key: info[key] for key in ("script", "node")}
    if "browser" in info:
        b = info["browser"]
        if not (isinstance(b, dict) and b.get("frontend") in ("preview", "packaged")
                and b.get("drainPolicy") in ("original", "limited", "pulsed")
                and isinstance(b.get("indexSha256"), str) and re.fullmatch(r"[0-9a-f]{64}", b["indexSha256"])
                and "sensorSeed" in b and (b["sensorSeed"] is None or type(b["sensorSeed"]) is int)):
            raise ValueError(f"{folder.name}: invalid browser metadata")
        result["browser"] = {key: b[key] for key in ("frontend", "drainPolicy", "sensorSeed", "indexSha256")}
    return result


def display(value):
    if value is MISSING:
        return "<missing>"
    if isinstance(value, (dict, list)):
        return f"<{type(value).__name__} of length {len(value)}>"
    if isinstance(value, Decimal):
        return str(value)
    return json.dumps(value)


def differences(old, new, pointer=""):
    """Report JSON Pointers in a stable order, keeping booleans distinct from numbers."""
    if isinstance(old, dict) and isinstance(new, dict):
        for key in sorted(old.keys() | new.keys()):
            part = key.replace("~", "~0").replace("/", "~1")
            yield from differences(old.get(key, MISSING), new.get(key, MISSING), f"{pointer}/{part}")
    elif isinstance(old, list) and isinstance(new, list):
        for i, (a, b) in enumerate(zip_longest(old, new, fillvalue=MISSING)):
            yield from differences(a, b, f"{pointer}/{i}")
    elif type(old) is not type(new) or old != new:
        yield {"path": pointer, "reference": display(old), "observed": display(new)}


def locate(root, selector, latest=False):
    runs = root / ".work" / "test-runs"
    if runs.resolve() != runs or not runs.is_dir():
        raise ValueError("Expected a local .work/test-runs directory")
    if latest:
        if not re.fullmatch(r"[\w-]+\.mjs", selector):
            raise ValueError("--latest expects a script name such as parity.mjs")
        # mkdtemp appends six random characters. Do not accidentally select
        # operations-en for operations or silently skip a partial run.
        matches = runs.glob(selector[:-4] + "-??????")
        folder = max(matches, key=lambda p: (p.stat().st_mtime_ns, p.name), default=None)
        if folder is None:
            raise ValueError(f"No runs found for {selector}")
    else:
        path = Path(selector)
        folder = runs / path if path.parent == Path(".") else root / path
    if folder.parent != runs or folder.resolve() != folder or not folder.is_dir():
        raise ValueError("Select a direct child of .work/test-runs")
    require_success(folder)
    info = metadata(folder)
    if latest and info["script"] != selector:
        raise ValueError(f"{folder.name}: script does not match run.json")
    names = {p.name for p in folder.glob("*.json")} - {"run.json", "outcome.json"}
    if not names:
        raise ValueError(f"{folder.name}: no result JSON files")
    script = info["script"]
    if script in PAIRED and names != PAIRED[script]:
        raise ValueError(f"{folder.name}: incomplete or unexpected report set for {script}")
    if script not in PAIRED and len(names) != 1:
        raise ValueError(f"{folder.name}: expected one result JSON for {script}")
    return folder, info, names


def compare(root, selector, against, latest):
    folder, info, names = locate(root, selector, latest)
    if against is not None:
        base, baseline, expected = locate(root, against)
        if base == folder:
            raise ValueError("Select two distinct runs")
        if expected != names or info["script"] != baseline["script"]:
            raise ValueError("Select runs with the same script and report names")
    else:
        base, baseline = root / "reports", None
        if not names <= ARCHIVES.get(info["script"], set()):
            raise ValueError(f"No published comparison for {info['script']}. Use --against with another run.")
    files = []
    for name in sorted(names):
        raw_ref, ref = read_json(base / name)
        raw, result = read_json(folder / name)
        changes = list(differences(ref, result))
        status = "MATCH" if raw == raw_ref else "DIFFERENT" if changes else "FORMAT"
        files.append({"name": name, "status": status, "changes": changes})
    return {"run": folder.name, "metadata": info, "against": base.name,
            "referenceMetadata": baseline, "files": files}


def describe(info):
    if not info:
        return "published"
    parts = [info["script"], "Node " + info["node"]]
    if browser := info.get("browser"):
        seed = "random" if browser["sensorSeed"] is None else browser["sensorSeed"]
        parts.extend([browser["frontend"], browser["drainPolicy"],
                      f"seed {seed}", "index " + browser["indexSha256"][:12]])
    return ", ".join(parts)


def print_result(result):
    if "error" in result:
        print(f"ERROR  {result['run']}  {result['error']}")
        return
    print(f"{result['against']} ({describe(result['referenceMetadata'])})")
    print(f" -> {result['run']} ({describe(result['metadata'])})")
    for item in result["files"]:
        changes = item["changes"]
        print(f"  {item['status']}  {item['name']}  {len(changes)} changed fields")
        for entry in changes[:12]:
            print(f"    {entry['path'] or '<root>'}  {entry['reference']} -> {entry['observed']}")
        if len(changes) > 12:
            print(f"    {len(changes)-12} more. Use --json for all changes.")
        if item["status"] == "FORMAT":
            print("    Equal JSON values, different bytes.")


def main(argv=None, *, root=ROOT):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("runs", nargs="+", help="Run folders or names under .work/test-runs")
    parser.add_argument("--latest", action="store_true", help="Select the newest directory for each named .mjs script")
    parser.add_argument("--against", help="Compare with this saved run instead of the published reports")
    parser.add_argument("--json", action="store_true", help="Print all changed fields as JSON")
    args = parser.parse_args(argv)
    results = []
    status = 0
    for name in args.runs:
        try:
            result = compare(root, name, args.against, args.latest)
            if any(item["status"] != "MATCH" for item in result["files"]):
                status = max(status, 1)
        except (OSError, ValueError) as exc:
            result = {"run": name, "error": str(exc)}
            status = 2
        results.append(result)
    if args.json:
        print(json.dumps(results, indent=2))
    else:
        for result in results:
            print_result(result)
    return status


if __name__ == "__main__":
    sys.exit(main())
