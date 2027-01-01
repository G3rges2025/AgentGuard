"""Optional Windows CUDA driver backend for the seven dense projections in each Qwen block.

Only this fixed, dimension-checked float32 dot product runs on CUDA. No toolkit, native
extension, user-supplied shader, generic code execution API or model downloads.
"""
import ctypes as c
from contextlib import contextmanager
import sys
import torch

PTR = c.c_void_p
U32 = c.c_uint32
U64 = c.c_uint64
TILE = 8
SHAPES = {(896, 896), (128, 896), (4864, 896), (896, 4864)}
NAMES = {"q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"}


def kernel():
    # Four warps per block, one output feature per warp, eight rows per tile.
    # Each lane accumulates every 32nd product; a warp shuffle sums the lanes.
    lines = ["""
.version 7.0
.target sm_70
.address_size 64
.visible .entry projection(
    .param .u64 inptr, .param .u64 weights, .param .u64 dest,
    .param .u32 inner, .param .u32 cols)
{
    .reg .b64 %d<10>;
    .reg .b32 %r<18>;
    .reg .f32 %f<24>;
    .reg .pred %p<3>;
    ld.param.u64 %d0,[inptr];
    ld.param.u64 %d1,[weights];
    ld.param.u64 %d2,[dest];
    ld.param.u32 %r0,[inner];
    ld.param.u32 %r1,[cols];
    mov.u32 %r2,%tid.x;
    and.b32 %r3,%r2,31;
    shr.u32 %r4,%r2,5;
    mov.u32 %r5,%ctaid.x;
    mad.lo.u32 %r6,%r5,4,%r4;
    mov.u32 %r7,%ctaid.y;
    shl.b32 %r7,%r7,3;
    mad.lo.u32 %r8,%r7,%r0,%r3;
    mad.lo.u32 %r9,%r6,%r0,%r3;
    mul.wide.u32 %d3,%r8,4;
    mul.wide.u32 %d4,%r9,4;
    add.u64 %d0,%d0,%d3;
    add.u64 %d1,%d1,%d4;
    mul.wide.u32 %d5,%r0,4;
    mov.u32 %r10,%r3;
"""]
    for i in range(TILE):
        lines.append(f"mov.f32 %f{i},0f00000000;")
    lines.append("PRODUCTS:\nld.global.f32 %f16,[%d1];\nmov.u64 %d6,%d0;")
    for i in range(TILE):
        lines.append(f"ld.global.f32 %f{i+8},[%d6]; add.u64 %d6,%d6,%d5;")
    for i in range(TILE):
        lines.append(f"fma.rn.f32 %f{i},%f16,%f{i+8},%f{i};")
    lines.append("""
    add.u64 %d0,%d0,128;
    add.u64 %d1,%d1,128;
    add.u32 %r10,%r10,32;
    setp.lt.u32 %p0,%r10,%r0;
    @%p0 bra PRODUCTS;
""")
    for offset in (16, 8, 4, 2, 1):
        for i in range(TILE):
            lines.append(f"shfl.sync.bfly.b32 %f17,%f{i},{offset},31,0xffffffff; "
                         f"add.f32 %f{i},%f{i},%f17;")
    lines.append("""
    setp.ne.u32 %p1,%r3,0;
    @%p1 bra DONE;
    mad.lo.u32 %r11,%r7,%r1,%r6;
    mul.wide.u32 %d7,%r11,4;
    add.u64 %d7,%d7,%d2;
    mul.wide.u32 %d8,%r1,4;
""")
    for i in range(TILE):
        lines.append(f"st.global.f32 [%d7],%f{i}; add.u64 %d7,%d7,%d8;")
    lines.append("DONE: ret;\n}")
    return "\n".join(lines).encode("ascii")


class Driver:
    """Single model lifetime. Each calling thread must enter current() before use."""
    def __init__(self):
        if sys.platform != "win32" or c.sizeof(PTR) != 8:
            raise RuntimeError("CUDA projection backend requires 64-bit Windows")
        self.lib = c.WinDLL("nvcuda.dll", winmode=0x00000800)  # system32 only
        self.context, self.module, self.function = PTR(), PTR(), PTR()
        self.allocations = []
        self.calls = 0
        self.capacity = 0
        self.input = self.output = None
        self.call("cuInit", U32(0))
        device = c.c_int()
        self.call("cuDeviceGet", c.byref(device), 0)
        self.device = device
        buf = c.create_string_buffer(256)
        self.call("cuDeviceGetName", buf, 256, device)
        self.name = buf.value.decode("ascii", errors="replace")
        self.call("cuDevicePrimaryCtxRetain", c.byref(self.context), device)
        try:
            with self.current():
                self.call("cuModuleLoadData", c.byref(self.module), c.c_char_p(kernel()))
                self.call("cuModuleGetFunction", c.byref(self.function), self.module, b"projection")
        except BaseException:
            self.close()
            raise

    def call(self, name, *args):
        status = getattr(self.lib, name)(*args)
        if status:
            raise RuntimeError(f"{name} failed ({status})")

    @contextmanager
    def current(self):
        if not self.context.value:
            raise RuntimeError("CUDA projection context closed")
        self.call("cuCtxPushCurrent_v2", self.context)
        try:
            yield
        finally:
            self.call("cuCtxPopCurrent_v2", c.byref(PTR()))

    def allocate(self, size):
        ptr = U64()
        self.call("cuMemAlloc_v2", c.byref(ptr), c.c_size_t(size))
        self.allocations.append(ptr)
        return ptr

    def weights(self, w):
        if (tuple(w.shape) not in SHAPES or w.device.type != "cpu" or w.dtype != torch.float32
                or not w.is_contiguous()):
            raise ValueError("Unexpected Qwen projection")
        size = w.numel() * 4
        ptr = self.allocate(size)
        self.call("cuMemcpyHtoD_v2", ptr, PTR(w.data_ptr()), c.c_size_t(size))
        return ptr

    def project(self, x, weights, shape):
        cols, width = shape
        if (shape not in SHAPES or x.device.type != "cpu" or x.dtype != torch.float32
                or x.shape[-1] != width or not 0 < x.numel() <= 192 * width):
            raise ValueError("Invalid projection input")
        rows = x.numel() // width
        padded = ((rows + TILE - 1) // TILE) * TILE
        if self.input is None:
            self.input = self.allocate(4 * 192 * 4864)
            self.output = self.allocate(4 * 192 * 4864)
        flat = x.reshape(rows, width).contiguous()
        if rows < padded:
            flat = torch.nn.functional.pad(flat, (0, 0, 0, padded - rows))
        out = torch.empty((padded, cols), dtype=torch.float32, device="cpu")
        self.call("cuMemcpyHtoD_v2", self.input, PTR(flat.data_ptr()), c.c_size_t(flat.numel()*4))
        args = [self.input, weights, self.output, U32(width), U32(cols)]
        params = (PTR * len(args))(*(c.addressof(a) for a in args))
        self.call("cuLaunchKernel", self.function, cols//4, padded//TILE, 1, 128, 1, 1,
                  0, None, params, None)
        self.call("cuMemcpyDtoH_v2", PTR(out.data_ptr()), self.output, c.c_size_t(out.numel()*4))
        self.calls += 1
        return out[:rows].view(*x.shape[:-1], cols)

    def close(self):
        if not self.context.value:
            return
        try:
            with self.current():
                for ptr in reversed(self.allocations):
                    self.call("cuMemFree_v2", ptr)
                if self.module.value:
                    self.call("cuModuleUnload", self.module)
        finally:
            self.call("cuDevicePrimaryCtxRelease_v2", self.device)
            self.context = PTR()


class Offload:
    """Replace only known Linear forwards. Keep originals for full CPU restoration."""
    def __init__(self, backbone):
        self.driver = Driver()
        self.originals = []
        try:
            with self.driver.current():
                for layer in backbone.layers:
                    for name, mod in layer.named_modules():
                        if name.split(".")[-1] in NAMES and isinstance(mod, torch.nn.Linear):
                            pointer = self.driver.weights(mod.weight)
                            shape, bias = tuple(mod.weight.shape), mod.bias
                            def compute(x, pointer=pointer, shape=shape, bias=bias):
                                result = self.driver.project(x, pointer, shape)
                                return result if bias is None else result + bias
                            self.originals.append((mod, mod.forward))
                            mod.forward = compute
                if len(self.originals) != 168:
                    raise ValueError("Unexpected number of Qwen projections")
        except BaseException:
            self.close()
            raise

    def close(self):
        for mod, old in self.originals:
            mod.forward = old
        self.originals.clear()
        self.driver.close()
