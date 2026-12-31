"""Windows-only process launcher for the read-only blind observer.

No administrator privilege. A temporary AppContainer profile is scoped to each run.
Only the newly materialized public observer tree is granted read/execute.
Use a capability-free AppContainer, check file isolation at startup,
address only the published snapshot, and inherit exactly three pipes. Never retry in a normal process.
"""

import ctypes as c
from ctypes import wintypes as w
import os
from pathlib import Path
import subprocess
import threading
import sys
import time
import atexit
import contextlib

if sys.platform != "win32":
    raise RuntimeError("Blind inference requires Windows AppContainer")
import msvcrt

P = c.c_void_p
Z = c.c_size_t
D = w.DWORD
B = w.BOOL
H = w.HANDLE
U = w.LPCWSTR
ref = c.byref
kernel = c.WinDLL("kernel32", use_last_error=True)
userenv = c.WinDLL("userenv", use_last_error=True)
adv = c.WinDLL("advapi32", use_last_error=True)
LAUNCH = threading.RLock()


def bind(dll, name, result, *arg):
    f = getattr(dll, name)
    f.argtypes = arg
    f.restype = result
    return f


def ok(x):
    if not x:
        raise c.WinError(c.get_last_error())
    return x


class Start(c.Structure):
    _fields_ = [
        ("cb", D),
        ("reserved", P),
        ("desktop", P),
        ("title", P),
        ("x", D),
        ("y", D),
        ("w", D),
        ("h", D),
        ("cx", D),
        ("cy", D),
        ("fill", D),
        ("flags", D),
        ("show", w.WORD),
        ("nr", w.WORD),
        ("reserved2", P),
        ("stdin", H),
        ("stdout", H),
        ("stderr", H),
        ("attrs", P),
    ]


class PI(c.Structure):
    _fields_ = [("process", H), ("thread", H), ("pid", D), ("tid", D)]


class Cap(c.Structure):
    _fields_ = [("sid", P), ("capabilities", P), ("count", D), ("reserved", D)]


class Basic(c.Structure):
    _fields_ = [
        ("processTime", c.c_int64),
        ("jobTime", c.c_int64),
        ("flags", D),
        ("min", Z),
        ("max", Z),
        ("count", D),
        ("affinity", Z),
        ("priority", D),
        ("sched", D),
    ]


class Limits(c.Structure):
    _fields_ = [("basic", Basic), ("io", c.c_uint64 * 6), ("sizes", Z * 4)]


derive = bind(userenv, "DeriveAppContainerSidFromAppContainerName", c.c_long, U, c.POINTER(P))
free_sid = bind(adv, "FreeSid", P, P)
to_text = bind(adv, "ConvertSidToStringSidW", B, P, c.POINTER(P))
free_local = bind(kernel, "LocalFree", P, P)
init_attrs = bind(kernel, "InitializeProcThreadAttributeList", B, P, D, D, c.POINTER(Z))
attr = bind(kernel, "UpdateProcThreadAttribute", B, P, D, Z, P, Z, P, P)
drop_attrs = bind(kernel, "DeleteProcThreadAttributeList", None, P)
create = bind(kernel, "CreateProcessW", B, U, w.LPWSTR, P, P, B, D, P, U, P, P)
close = bind(kernel, "CloseHandle", B, H)
job_create = bind(kernel, "CreateJobObjectW", H, P, U)
job_set = bind(kernel, "SetInformationJobObject", B, H, c.c_int, P, D)
job_add = bind(kernel, "AssignProcessToJobObject", B, H, H)
resume = bind(kernel, "ResumeThread", D, H)
wait = bind(kernel, "WaitForSingleObject", D, H, D)
terminate = bind(kernel, "TerminateProcess", B, H, w.UINT)
exit_code = bind(kernel, "GetExitCodeProcess", B, H, c.POINTER(D))
open_token = bind(adv, "OpenProcessToken", B, H, D, c.POINTER(H))
get_token = bind(adv, "GetTokenInformation", B, H, c.c_int, P, D, c.POINTER(D))


@contextlib.contextmanager
def identity(name):
    p = P()
    hr = derive("Tide.ReadOnly." + name, ref(p))
    if hr < 0:
        raise OSError("Cannot derive AppContainer SID: " + str(hr))
    try:
        yield p
    finally:
        free_sid(p)


def sid_value(p):
    t = P()
    ok(to_text(p, ref(t)))
    try:
        return c.wstring_at(t)
    finally:
        free_local(t)


def grant(folder, name):
    with identity(name) as sid:
        principal = sid_value(sid)
    # The directory must be a fresh, empty observer tree, never the project.
    if folder.is_symlink() or any(folder.iterdir()) or folder.parent.name != "chamber":
        raise ValueError("Unsafe AppContainer grant target")
    base = Path(os.environ["SYSTEMROOT"]) / "System32" / "icacls.exe"
    subprocess.run(
        [str(base), str(folder), "/grant", "*" + principal + ":(OI)(CI)(RX)"],
        capture_output=True,
        check=True,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )


def verify_token(proc, expected):
    token = H()
    ok(open_token(proc, 8, ref(token)))
    try:

        def query(code):
            n = D()
            get_token(token, code, None, 0, ref(n))
            if not 1 <= n.value <= 65536:
                raise OSError("Invalid token length")
            buf = c.create_string_buffer(n.value)
            ok(get_token(token, code, buf, n.value, ref(n)))
            return buf

        inside = D.from_buffer(query(29)).value
        count = D.from_buffer(query(30)).value
        buf = query(31)
        sid = P.from_buffer(buf)
        if inside != 1 or count or not sid.value or sid_value(sid) != sid_value(expected):
            raise OSError("Observer token check failed")
        return dict(appContainer=True, capabilities=count, packageOptOut=False, jobLimit=1)
    finally:
        close(token)


create_profile = bind(userenv, "CreateAppContainerProfile", c.c_long, U, U, U, P, D, c.POINTER(P))
delete_profile = bind(userenv, "DeleteAppContainerProfile", c.c_long, U)
LIVE = set()
OWNED = set()


# Windows may skip atexit on console close. Only handle the console closing,
# sign-out and shutdown here. Ctrl+C retains normal Python shutdown handling.
@c.WINFUNCTYPE(B, D)
def _closing(code):
    if code in (2, 5, 6):
        for item in tuple(OWNED):
            with contextlib.suppress(Exception):
                item.close()
    return False


def enable_cleanup():
    ok(bind(kernel, "SetConsoleCtrlHandler", B, P, B)(_closing, True))


def remove_profile(tag):
    if tag not in LIVE:
        return
    for i in range(8):
        hr = delete_profile(tag)
        if hr == 0:
            LIVE.remove(tag)
            return
        time.sleep(0.06 * (i + 1))
    raise OSError("Temporary profile cleanup failed " + str(hr))


@atexit.register
def teardown():
    for tag in list(LIVE):
        remove_profile(tag)


def prepare_profile(name, sid):
    tag = "Tide.ReadOnly." + name
    tmp = P()
    hr = create_profile(
        tag, "TIDE blind run", "Temporary local TIDE observation chamber", None, 0, ref(tmp)
    )
    if hr < 0:
        raise OSError("Could not create fresh AppContainer profile " + hex(hr & 0xFFFFFFFF))
    LIVE.add(tag)
    try:
        if sid_value(sid) != sid_value(tmp):
            raise OSError("Container identity changed")
    except BaseException:
        remove_profile(tag)
        raise
    finally:
        free_sid(tmp)
    return tag


class Process:
    def __init__(self, folder, name, mode, kind):
        if mode not in ("drain", "supply") or kind not in (
            "adaptive",
            "sparse",
            "monitor",
            "auto",
            "field",
            "six",
            "seven",
            "seven_batch",
            "six_batch",
        ):
            raise ValueError("Observer choice")
        self.job = None
        self.proc = None
        self.pid = None
        self.profile = None
        exe = folder / "runtime" / "python" / "python.exe"
        wd = os.environ["SYSTEMROOT"]
        vars = {
            "SYSTEMROOT": wd,
            "WINDIR": wd,
            "PATH": wd + "\\System32",
            "OPENBLAS_NUM_THREADS": "1",
            "OMP_NUM_THREADS": "1",
            "MKL_NUM_THREADS": "1",
            "TEMP": str(folder / ".run"),
            "TMP": str(folder / ".run"),
        }
        vars.update(
            USERPROFILE=str(folder / ".run"),
            APPDATA=str(folder / ".run"),
            LOCALAPPDATA=str(folder / ".run"),
            SystemDrive=Path(wd).drive,
            USERNAME="TIDE",
            USERDOMAIN="TIDE",
            ProgramData=str(folder / ".run"),
        )
        env = c.create_unicode_buffer("\0".join(k + "=" + vars[k] for k in sorted(vars)) + "\0\0")
        line = c.create_unicode_buffer(
            subprocess.list2cmdline(
                [
                    str(exe),
                    "-I",
                    "-B",
                    "-X",
                    "utf8",
                    "-u",
                    "-m",
                    "seven_batch"
                    if kind in ("six_batch", "seven_batch")
                    else "seven_worker"
                    if kind == "seven"
                    else "six_worker"
                    if kind == "six"
                    else "model_worker"
                    if kind in ("auto", "field")
                    else "blind_worker",
                    mode,
                    kind,
                ]
            )
        )
        with LAUNCH, identity(name) as sid, contextlib.ExitStack() as guard:
            endpoints = []
            for source in [True, False, False]:
                a, b = os.pipe()
                child, parent = (a, b) if source else (b, a)
                guard.callback(os.close, child)
                endpoints.append((child, parent))
            self.stdin = os.fdopen(endpoints[0][1], "wb")
            self.stdout = os.fdopen(endpoints[1][1], "rb")
            self.stderr = os.fdopen(endpoints[2][1], "rb")
            try:
                handles = []
                for fd, _ in endpoints:
                    os.set_inheritable(fd, True)
                    handles.append(msvcrt.get_osfhandle(fd))
                tab = (H * 3)(*handles)
                size = Z()
                init_attrs(None, 2, 0, ref(size))
                data = c.create_string_buffer(size.value)
                ok(init_attrs(data, 2, 0, ref(size)))
                guard.callback(drop_attrs, data)
                cap = Cap(sid, None, 0, 0)
                items = [(0x20002, tab)]
                items.extend([(0x20009, cap)])
                for key, item in items:
                    ok(attr(data, 0, key, ref(item), c.sizeof(item), None, None))
                start = Start()
                start.cb = c.sizeof(start)
                start.flags = 0x101
                start.stdin, start.stdout, start.stderr = handles
                start.attrs = c.addressof(data)
                info = PI()
                self.job = ok(job_create(None, None))
                limits = Limits()
                limits.basic.flags = 0x2000 | 0x8 | 0x100
                limits.basic.count = 1
                limits.sizes[0] = 2 * 1024**3
                ok(job_set(self.job, 9, ref(limits), c.sizeof(limits)))
                flags = 0x08000000 | 0x00080000 | 0x00000400 | 0x00000004
                params = (
                    str(exe),
                    line,
                    None,
                    None,
                    True,
                    flags,
                    env,
                    str(folder),
                    ref(start),
                    ref(info),
                )
                self.profile = prepare_profile(name, sid)
                OWNED.add(self)
                ok(create(*params))
                self.proc = info.process
                self.pid = info.pid
                guard.callback(close, info.thread)
                ok(job_add(self.job, self.proc))
                self.proof = verify_token(self.proc, sid)
                if resume(info.thread) == 0xFFFFFFFF:
                    raise c.WinError(c.get_last_error())
            except BaseException:
                self.close()
                raise

    def wait(self, ms=4000):
        if not self.proc:
            return None
        if wait(self.proc, ms) != 0:
            return None
        code = D()
        ok(exit_code(self.proc, ref(code)))
        return code.value

    def close(self):
        if self.proc:
            if self.wait(0) is None:
                terminate(self.proc, 1)
                wait(self.proc, 2000)
            close(self.proc)
            self.proc = None
        if self.job:
            close(self.job)
            self.job = None
        for pipe in (self.stdin, self.stdout, self.stderr):
            with contextlib.suppress(OSError):
                pipe.close()
        if self.profile:
            remove_profile(self.profile)
            self.profile = None
        OWNED.discard(self)
