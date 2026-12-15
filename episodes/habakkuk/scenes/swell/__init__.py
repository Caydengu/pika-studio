"""Metre-scale deep-water surface. Assign a material reading point float 'foam'.

Blender 4.2, Linux, C++17 and OpenMP. A saved blend preserves the current
surface. Build in the render process to animate, including subframe samples.
"""

import ctypes as ct
import functools
import hashlib
import math
import os
from pathlib import Path
import subprocess
import tempfile
import weakref

import numpy as np
from .motion import couple_ship as couple_ship


@functools.lru_cache(maxsize=1)
def _library():
    src = Path(__file__).with_name("sea.cpp")
    compiler = os.environ.get("CXX", "g++")
    flags = ["-std=c++17", "-O3", "-ffast-math", "-fopenmp", "-shared", "-fPIC"]
    key = hashlib.sha256(src.read_bytes() + repr([compiler, flags]).encode()).hexdigest()[:20]
    base = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache"))
    cache = Path(os.environ.get("SWELL_CACHE", base / "pika-studio" / "swell"))
    cache.mkdir(mode=0o700, parents=True, exist_ok=True)
    if cache.is_symlink() or cache.stat().st_uid != os.getuid() or cache.stat().st_mode & 0o022:
        raise RuntimeError("Use a private build directory for SWELL_CACHE")
    binary = cache / f"swell-{key}.so"
    if binary.is_symlink():
        raise RuntimeError("Unexpected symbolic link in the compiler cache")
    if not binary.exists():
        with tempfile.TemporaryDirectory(dir=cache) as folder:
            target = Path(folder) / binary.name
            subprocess.run([compiler, *flags, str(src), "-o", str(target)], check=True)
            target.replace(binary)
    lib = ct.CDLL(str(binary))
    lib.sea_new.argtypes = [ct.c_float, ct.c_int, ct.c_float, ct.c_float, ct.c_uint32]
    lib.sea_new.restype = ct.c_void_p
    lib.sea_update.argtypes = [ct.c_void_p, ct.c_double, ct.c_void_p, ct.c_void_p]
    lib.sea_update.restype = None
    lib.sea_probe.argtypes = [ct.c_void_p, ct.c_double, ct.c_int, ct.c_void_p, ct.c_void_p]
    lib.sea_probe.restype = ct.c_int
    lib.sea_free.argtypes = [ct.c_void_p]
    lib.sea_free.restype = None
    return lib


class _Surface:
    def __init__(self, size, n, height, wind, seed):
        self.lib = _library()
        self.handle = self.lib.sea_new(size, n, height, wind, seed)
        if not self.handle:
            raise MemoryError("Cannot allocate spectral surface")
        weakref.finalize(self, self.lib.sea_free, self.handle)
        self.xyz = np.empty(((n + 1) ** 2, 3), dtype=np.float32)
        self.foam = np.empty((n + 1) ** 2, dtype=np.float32)

    def probe(self, t, points):
        xy = np.ascontiguousarray(points, dtype=np.float32).reshape(-1, 2)
        z = np.empty(len(xy), dtype=np.float32)
        if self.lib.sea_probe(self.handle, t, len(xy), xy.ctypes.data, z.ctypes.data):
            raise ValueError("A ship footprint misses the displaced ocean mesh")
        return z

    def prop_sample(self, scene):
        # A higher rate on a propeller adds shutter evaluations for every
        # object. Cycles asks for these meshes only at center and both ends.
        if self.center is None:
            return False
        dt = abs(scene.frame_current_final - self.center)
        return 0.0001 < dt < scene.render.motion_blur_shutter * 0.5 - 0.0001

    def sample(self, t):
        self.lib.sea_update(self.handle, t, self.xyz.ctypes.data, self.foam.ctypes.data)


def build_sea(*, size=2400.0, resolution=900, height=1.65, start_time=0.0, wind=12.0, seed=1943):
    """Square centered on the origin, with a denser region around the ship.

    'height' is the target significant wave height, 'wind' is wind speed in
    m/s. Frame 1 is start_time in seconds. The prevailing wind travels along
    (+.8575, +.5145) and longer swells cross it toward (+.9397, -.3420).
    The perimeter has zero displacement to mate with a flat horizon ring.
    Set SWELL_CACHE to override the per-user compiler cache.
    """
    import bpy

    n = int(resolution)
    if (
        n < 2
        or n > 8192
        or not all(map(math.isfinite, [size, height, wind, start_time]))
        or min(size, wind) <= 0
        or height < 0
    ):
        raise ValueError(
            "Expected 2 to 8192 grid intervals, finite positive size and wind, nonnegative height"
        )
    scene = bpy.context.scene
    surface = _Surface(size, n, height, wind, seed)
    mesh = bpy.data.meshes.new("Atlantic • wind sea and swell")
    mesh.vertices.add((n + 1) ** 2)
    mesh.loops.add(4 * n * n)
    mesh.polygons.add(n * n)
    corners = np.arange((n + 1) ** 2, dtype=np.int32).reshape(n + 1, n + 1)
    loops = np.stack([corners[:-1, :-1], corners[:-1, 1:], corners[1:, 1:], corners[1:, :-1]], -1)
    mesh.loops.foreach_set("vertex_index", loops.ravel())
    mesh.polygons.foreach_set("loop_start", np.arange(0, 4 * n * n, 4, dtype=np.int32))
    mesh.polygons.foreach_set("use_smooth", np.ones(n * n, dtype=bool))
    mesh.attributes.new("foam", "FLOAT", "POINT")
    obj = bpy.data.objects.new("Atlantic • spectral surface", mesh)
    bpy.context.collection.objects.link(obj)
    last = None
    surface.center = None
    surface.motion_meshes = [obj]

    def begin(sc, *args):
        r = sc.render
        surface.center = None
        if (
            update in bpy.app.handlers.frame_change_pre
            and r.engine == "CYCLES"
            and r.use_motion_blur
            and r.motion_blur_position == "CENTER"
            and r.frame_map_old == r.frame_map_new
            and all(ob.cycles.motion_steps == 1 for ob in surface.motion_meshes)
        ):
            surface.center = sc.frame_current_final

    def end(sc, *args):
        surface.center = None

    bpy.app.handlers.render_pre.append(begin)
    bpy.app.handlers.render_post.append(end)
    bpy.app.handlers.render_cancel.append(end)

    def update(scene, depsgraph=None):
        nonlocal last
        try:
            data = obj.data
        except ReferenceError:
            bpy.app.handlers.frame_change_pre.remove(update)
            return
        t = start_time + (scene.frame_current_final - 1) * scene.render.fps_base / scene.render.fps
        if last == t or surface.prop_sample(scene):
            return
        surface.sample(t)
        data.attributes["position"].data.foreach_set("vector", surface.xyz.ravel())
        data.attributes["foam"].data.foreach_set("value", surface.foam)
        data.update(calc_edges=last is None)
        last = t

    update.swell = (obj, surface, start_time)
    update(scene)
    bpy.app.handlers.frame_change_pre.append(update)
    return obj
