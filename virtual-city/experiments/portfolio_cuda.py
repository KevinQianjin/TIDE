"""Optional CUDA scoring of diagnostic policy candidates, with CPU reference.

Uses the installed NVIDIA driver only. The simulation and per-visit Bayesian
updates do not depend on CUDA. No compilation cache is required.
"""
import ctypes as c
import os
import numpy as np

# Each thread scores one cost/benefit policy on one training episode.
# Scores use the diagnostic state at the first comparison checkpoint.
# The kernel returns the continuation indicator. Harm, noisy labels and
# adjudication remain offline and are never inputs to the deployed policy.
PTX = b"""
.version 7.0
.target sm_70
.address_size 64
.visible .entry decide(.param .u64 x, .param .u64 w, .param .u64 y,
                       .param .u32 n, .param .u32 m)
{
    .reg .b32 %r<9>;
    .reg .b64 %a<10>;
    .reg .pred %p<4>;
    .reg .f32 %f<15>;
    ld.param.u64 %a0, [x];
    ld.param.u64 %a1, [w];
    ld.param.u64 %a2, [y];
    ld.param.u32 %r0, [n];
    ld.param.u32 %r1, [m];
    mov.u32 %r2, %ctaid.x;
    mov.u32 %r3, %tid.x;
    mov.u32 %r4, %ctaid.y;
    mad.lo.u32 %r5, %r2, 128, %r3;
    setp.ge.u32 %p0, %r5, %r0;
    @%p0 bra END;
    setp.ge.u32 %p1, %r4, %r1;
    @%p1 bra END;
    mul.wide.u32 %a3, %r5, 16;
    mul.wide.u32 %a4, %r4, 16;
    add.u64 %a5, %a0, %a3;
    add.u64 %a6, %a1, %a4;
    ld.global.v4.f32 {%f0,%f1,%f2,%f3}, [%a5];
    ld.global.v4.f32 {%f4,%f5,%f6,%f7}, [%a6];
    mul.rn.f32 %f8, %f1, %f5;
    add.rn.f32 %f9, %f8, %f4;
    mul.rn.f32 %f10, %f2, %f6;
    add.rn.f32 %f11, %f9, %f10;
    mul.rn.f32 %f12, %f3, %f7;
    add.rn.f32 %f13, %f11, %f12;
    setp.le.f32 %p2, %f0, %f13;
    selp.u32 %r7, 1, 0, %p2;
    mad.lo.u32 %r6, %r4, %r0, %r5;
    cvt.u64.u32 %a7, %r6;
    add.u64 %a8, %a2, %a7;
    st.global.u8 [%a8], %r7;
END:
    ret;
}
"""


def cpu(x, w):
    a, b, c0, d = x.T
    e, f, g, h = w.T[:, :, None]
    return (a <= (((e + b*f) + c0*g) + d*h)).astype(np.uint8)


def cuda(x, w):
    os.environ["CUDA_CACHE_DISABLE"] = "1"
    driver = c.WinDLL("nvcuda.dll") if os.name == "nt" else c.CDLL("libcuda.so.1")
    def call(name, *args):
        code = getattr(driver, name)(*args)
        if code:
            raise RuntimeError(f"CUDA {name} returned {code}")
    call("cuInit", 0)
    device = c.c_int()
    call("cuDeviceGet", c.byref(device), 0)
    desc = c.create_string_buffer(128)
    call("cuDeviceGetName", desc, len(desc), device)
    ctx, module, function = c.c_void_p(), c.c_void_p(), c.c_void_p()
    call("cuDevicePrimaryCtxRetain", c.byref(ctx), device)
    alloc = []
    try:
        call("cuCtxSetCurrent", ctx)
        call("cuModuleLoadData", c.byref(module), c.c_char_p(PTX))
        call("cuModuleGetFunction", c.byref(function), module, b"decide")
        assert x.dtype == w.dtype == np.float32 and x.shape[1] == w.shape[1] == 4
        assert x.flags.c_contiguous and w.flags.c_contiguous
        assert len(x)*len(w) < 2**31 and len(w) < 65536
        out = np.empty((len(w), len(x)), np.uint8)
        for a in (x,w,out):
            buf = c.c_uint64()
            call("cuMemAlloc_v2", c.byref(buf), c.c_size_t(a.nbytes))
            alloc.append(buf)
            if a is not out:
                call("cuMemcpyHtoD_v2", buf, c.c_void_p(a.ctypes.data), c.c_size_t(a.nbytes))
        args = [*alloc, c.c_uint32(len(x)), c.c_uint32(len(w))]
        addresses = (c.c_void_p*len(args))(*(c.addressof(v) for v in args))
        call("cuLaunchKernel", function, (len(x)+127)//128, len(w), 1, 128,1,1,
             0, c.c_void_p(), addresses, c.c_void_p())
        call("cuMemcpyDtoH_v2", c.c_void_p(out.ctypes.data), alloc[2], c.c_size_t(out.nbytes))
        return out, desc.value.decode()
    finally:
        for buf in alloc:
            call("cuMemFree_v2", buf)
        if module:
            call("cuModuleUnload", module)
        call("cuDevicePrimaryCtxRelease_v2", device)


if __name__ == "__main__":
    rng = np.random.default_rng(42197)
    x, w = (rng.normal(size=(n,4)).astype(np.float32) for n in (4139, 2106))
    result, name = cuda(x,w)
    np.testing.assert_array_equal(result, cpu(x,w))
    print(name, result.size, "decisions agree")
