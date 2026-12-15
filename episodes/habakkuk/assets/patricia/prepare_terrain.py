"""Rebuild the baked Jasper background relief offline. The Blender scene only reads the NPZ.
Usage: python prepare_terrain.py N52W119.hgt.zip pyramid.npz
Needs numpy, scipy, numba. The source is NASA/USGS SRTM3 v2.1, see CREDITS.md.
"""

import hashlib
import zipfile
import sys
from pathlib import Path
import numpy as np
from scipy.ndimage import map_coordinates, gaussian_filter, distance_transform_edt
from numba import njit


def terrain(path):
    # 3 arc second samples in row-major order, first sample at 53N,119W.
    assert (
        hashlib.sha256(path.read_bytes()).hexdigest()
        == "facd861edbf6b099ac5a83199e56c4632f54af43cbee4790ab6cbdb19329da2c"
    )
    with zipfile.ZipFile(path) as tile:
        dem = np.frombuffer(tile.read("N52W119.hgt"), ">i2").reshape(1201, 1201).astype("f")
    void = dem < 0
    nearest = distance_transform_edt(void, return_indices=True, return_distances=False)
    dem[void] = dem[tuple(nearest[:, void])]
    dem[void] = gaussian_filter(dem, 1.6)[void]
    x, y = np.meshgrid(np.arange(-3600, 3601, 6), np.arange(1500, 7801, 6))
    heading = np.deg2rad(325.8)
    north = y * np.cos(heading) - x * np.sin(heading)
    east = x * np.cos(heading) + y * np.sin(heading)
    uv = np.array([(53 - 52.90278 - north / 111175) * 1200, (-118.10194 + 119 + east / 67007) * 1200])
    assert uv.min() >= 0 and uv.max() < 1200
    return map_coordinates(dem, uv, order=3) - 1176.28


@njit(cache=True)
def rain(z, count, seed):
    # Aesthetic sub-grid drainage. Never use this as surveyed data.
    np.random.seed(seed)
    row, col = z.shape
    flux = np.zeros_like(z)
    for i in range(count):
        x = 4 + np.random.random() * (col - 9)
        y = 4 + np.random.random() * (row - 9)
        water = 1.0
        sediment = 0.0
        dx = 0.0
        dy = 0.0
        for _ in range(90):
            ii, j = int(x), int(y)
            u, v = x - ii, y - j
            a, b, c, d = z[j, ii], z[j, ii + 1], z[j + 1, ii], z[j + 1, ii + 1]
            gx = (b - a) * (1 - v) + (d - c) * v
            gy = (c - a) * (1 - u) + (d - b) * u
            dx = dx * 0.68 - gx * 0.23
            dy = dy * 0.68 - gy * 0.23
            mag = (dx * dx + dy * dy) ** 0.5
            if mag < 0.01:
                break
            dx /= mag
            dy /= mag
            descent = -gx * dx - gy * dy
            cap = max(0, descent) * water * 0.59
            e = (sediment - cap) * (0.48 if cap < sediment else 0.24)
            if descent < 0:
                e = min(sediment, -descent + 0.024)
            e = max(-0.34, min(0.49, e))
            sediment -= e
            flux[j, ii] += water
            z[j, ii] += e * (1 - u) * (1 - v)
            z[j + 1, ii] += e * (1 - u) * v
            z[j, ii + 1] += e * u * (1 - v)
            z[j + 1, ii + 1] += e * u * v
            x += dx
            y += dy
            if x < 2 or x > col - 3 or y < 2 or y > row - 3:
                break
            water *= 0.982
            if descent < -0.8:
                break
    return flux


def carve(z):
    rng = np.random.default_rng(1894)
    row, col = z.shape
    v, u = np.mgrid[:row, :col]

    def rough(step):
        samples = rng.normal(size=(int(row / step) + 6, int(col / step) + 6)).astype("f")
        return map_coordinates(samples, [v / step + 2, u / step + 2], order=3)

    # Alternate massive and fractured outcrops. Preserve the low-frequency skyline.
    fractured = np.clip(0.65 + 0.35 * rough(92) + 0.19 * rough(19), 0.15, 1.42)
    relief = np.clip((z - 180) / 510, 0.17, 1.0)
    detail = np.zeros_like(z)
    for step, amp in [(24, 14), (12, 10), (6, 5), (3, 2.7), (1.5, 1.9)]:
        detail += amp * (0.62 - np.abs(rough(step)))
    h = z + detail * relief * fractured * 0.69
    # Compute larger catchments on the smooth slopes before adding broken outcrops.
    y = gaussian_filter(h, 3.6)
    channels = rain(y.copy(), 368000, 6415)
    score = gaussian_filter(np.log1p(channels), 0.82)
    drainage = np.maximum(score - gaussian_filter(score, 11), 0.0)
    h -= np.minimum(drainage, 3.8) * 9.66 * relief
    flow = rain(h, 245000, 88327)
    h += relief * fractured * (0.99 * rough(1.25) + 1.9 * rough(3.2))
    flow += rain(h, 152000, 5597)
    h += relief * fractured * (1.13 * rough(1.35) + 0.69 * rough(2.54))
    # Compensate net erosion while retaining the new subpixel drainage.
    h += gaussian_filter(z - h, 19)
    h = np.clip(h, z - 48, z + 39)
    assert np.isfinite(h).all()
    curvature = gaussian_filter(h, 3.7) - h
    gully = np.clip(
        0.13 + 0.024 * curvature + 0.069 * np.log(1 + gaussian_filter(flow, 1.2)) + 0.195 * drainage, 0, 1
    )
    return np.round(h * 10).astype("<i2"), np.uint8(gully * 255)


if __name__ == "__main__":
    elev, pocket = carve(terrain(Path(sys.argv[1])))
    print(elev.shape, np.percentile(elev, [0, 50, 99, 100]), np.percentile(pocket, [1, 15, 50, 95]))
    np.savez_compressed(sys.argv[2], elevation=elev, gully=pocket)
