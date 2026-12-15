"""Mirror the ocean choice in scenes/ocean.py and scenes/flight.py without importing bpy."""

import hashlib
import os
from pathlib import Path
import shutil
import sys

from .project import need


def ocean_backend(shot):
    if any(Path(p).is_relative_to("scenes/swell") for p in shot.inputs):
        return "swell" if sys.platform.startswith("linux") else "native"
    return None


def swell_cache(ep):
    return Path(os.environ.get("SWELL_CACHE", ep.path("cache", "swell")))


def preflight_swell(ep, shot):
    """Check a cold Linux build only. A cached extension needs no compiler."""
    ep.require_source()
    backend = ocean_backend(shot)
    if backend != "swell":
        return backend

    # Match scenes/swell/_library's cache key, including the literal CXX setting.
    src = ep.home / "scenes/swell/sea.cpp"
    compiler = os.environ.get("CXX", "g++")
    flags = ["-std=c++17", "-O3", "-ffast-math", "-fopenmp", "-shared", "-fPIC"]
    key = hashlib.sha256(src.read_bytes() + repr([compiler, flags]).encode()).hexdigest()[:20]
    cache = swell_cache(ep)
    binary = cache / f"swell-{key}.so"
    if cache.exists():
        stat = cache.stat()
        need(
            cache.is_dir()
            and not cache.is_symlink()
            and stat.st_uid == os.getuid()
            and not stat.st_mode & 0o022,
            f"Use a private build directory for SWELL_CACHE instead of {cache}",
        )
    need(not binary.is_symlink(), f"Unexpected symbolic link in SWELL_CACHE: {binary}")
    if binary.exists():
        need(binary.is_file() and binary.stat().st_size, f"Remove damaged swell cache entry {binary}")
    elif not shutil.which(compiler):
        raise FileNotFoundError(
            f"{shot.id} needs the Linux swell extension. Cannot find {compiler!r}. "
            "Install g++ with OpenMP or set CXX to a C++17 compiler with OpenMP support."
        )
    return backend
