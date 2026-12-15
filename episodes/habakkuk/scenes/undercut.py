"""Break up the grazing reflection along the broad side of the exposed ice."""

import numpy as np
import floe


def weather(wall):
    """Clip the lower faces into a few weathered bays, preserving the foam contact ring."""
    mesh = wall.data
    shape = (len(mesh.vertices) // wall["curve_count"], wall["curve_count"])
    xyz = np.empty(shape + (3,), "f")
    mesh.vertices.foreach_get("co", xyz.ravel())
    # Work along the seaward edge, tapering before the corners.
    top = xyz[-1]
    active = (top[:, 0] > 43) & (top[:, 1] > -283) & (top[:, 1] < 234)
    x, y, z = xyz[:, active].transpose(2, 0, 1)
    near = floe._ramp((y + 274) / 15) * floe._ramp((-185 - y) / 24)
    edge = floe._ramp((y + 212) / 38) * floe._ramp((229 - y) / 21)
    rng = np.random.default_rng(70951)

    def frost(u, v, w, h):
        a = (u + 300) / w
        b = (v + 16) / h
        i0 = min(0, np.floor(a.min()))
        j0 = min(0, np.floor(b.min()))
        a, b = a - i0, b - j0
        i, j = np.floor(a).astype(int), np.floor(b).astype(int)
        grid = rng.uniform(-1, 1, (j.max() + 2, i.max() + 2)).astype("f")
        a, b = a - i, b - j
        below = grid[j, i] * (1 - a) + grid[j, i + 1] * a
        above = grid[j + 1, i] * (1 - a) + grid[j + 1, i + 1] * a
        return below * (1 - b) + above * b

    warp = frost(y, z, 13.1, 6.8)
    shelf = frost(y, z + 0.34 * warp, 6.3, 0.68)
    shatter = frost(y, z, 1.23, 0.31)
    mass = frost(y, z, 38.3, 19.7)
    line = z - 0.67 * warp - 0.22 * shelf - 0.105 * shatter
    clip = floe._ramp((z - 1.17) / 0.97) * floe._ramp((13.7 - z) / 0.81) * edge
    # Unequal slopes at the two ends of each bay and fresh fractures
    # from different bedding planes. Layering travels in depth too.
    depth = np.zeros_like(x)
    for loc, width, crown, drop, lean in [
        (-171, 6.6, 4.28, 1.1, 0.93),
        (-155, 17, 6.8, 1.05, -1.18),
        (-104, 16.7, 8.2, 1.79, 0.54),
        (-8, 9.41, 4.11, 0.89, 0.23),
        (26, 32.65, 5.41, 1.86, -0.38),
        (78, 9.18, 8.76, 1.31, 0.67),
        (145.2, 22.3, 4.63, 1.75, -0.25),
        (191.0, 7.18, 10.42, 1.43, 0.27),
    ]:
        off = y - loc + lean * (line - 5) + warp * 1.29 + 0.4 * shatter
        cap = crown - line + lean * 0.21 * off - 0.006 * off**2 + shelf * 0.75
        side = np.minimum(width + 0.61 * off, width * 0.77 - off)
        keel = drop - 0.069 * (x - 44) - 0.07 * line + 0.025 * off + 0.111 * shelf + 0.14 * shatter
        cut = np.minimum(np.minimum(1.58 * cap, 0.83 * side), keel)
        depth = np.maximum(depth, cut)
    battered = floe._ramp(1.64 * (depth + 0.29))
    # A polished hollow tucked underneath the broken shelf.
    band = floe._ramp(3.66 - line) * floe._ramp((0.7 + mass - 0.54 * shelf) * 1.4)
    loss = np.maximum(depth, band * (0.55 + 0.4 * warp + 0.25 * shatter))
    # A glaze catches reflected daylight on uneven ledges.
    vein = frost(y, z - 0.049 * (y + 90) - warp * 0.46, 8.7, 0.57)
    peel = floe._ramp((0.53 + 0.57 * warp + 0.36 * shatter + 0.21 * mass) * 1.7)
    facets = (0.19 * vein + 0.09 * shatter + 0.09 * shelf) * peel
    xyz[:, active, 0] = x - clip * (loss + facets)
    # Shallow crumbling over the polished facets near the camera.
    # Preserve the intersection of waves and wall.
    ridge = frost(y, z + 0.14 * (y + 214), 3.6, 0.23)
    scar = floe._ramp((0.48 * mass + 0.94 * warp + 0.71 * vein - 0.12 + 0.32 * shatter) * 2.45)
    glass = floe._ramp(1.56 * (0.41 + shelf + 0.60 * mass + 0.47 * shatter))
    bay = near * floe._ramp((z - 1.17) / 0.97) * floe._ramp((13.65 - z) / 1.21)
    shingle = frost(y + 0.15 * line, z + 0.058 * (y + 210), 5.7, 2.5)
    plates = floe._ramp(
        (0.37 * shingle + 0.44 * mass + 0.22 * vein - 0.12 + 0.26 * warp + 0.06 * shatter) * 4.9
    )
    chip = floe._ramp((0.63 * plates + 0.39 * glass + 0.48 * scar + 0.16 * shatter - 0.35) * 3)
    grit = bay * (0.14 * plates + 0.078 * scar + 0.028 * vein + chip * (0.062 * ridge + 0.061 * shatter))
    xyz[:, active, 0] -= grit
    mesh.vertices.foreach_set("co", xyz.ravel())
    attr = mesh.attributes[floe._TINT]
    rgba = np.empty(shape + (4,), "f")
    attr.data.foreach_get("color", rgba.ravel())
    rgb = rgba[:, active, :3]
    # Bare cores give way to opaque patches of frozen brine.
    dark = clip * floe._ramp(depth * 0.91)
    rgb *= 1 - dark[:, :, None] * (0.43, 0.26, 0.16)
    chalk = (
        clip
        * floe._ramp((0.38 * warp + 0.26 * mass + 0.33 * shelf + 0.28 * shatter - 0.12) * 3)
        * battered
    )
    rgb += (chalk[:, :, None] * np.maximum(0, (1, 0.98, 0.94) - rgb)) * 0.52
    rgb *= 1 - (bay * scar)[:, :, None] * (0.45, 0.25, 0.12)
    granular = bay * glass * floe._ramp(1.21 * (0.7 + 0.69 * shatter + 0.27 * ridge - 0.53 * vein))
    rgb += granular[:, :, None] * np.maximum(0, (1, 0.98, 0.94) - rgb) * 0.39
    rgba[:, active, :3] = rgb
    salt = mesh.attributes["Shelf rime"]
    coat = np.empty(shape, "f")
    salt.data.foreach_get("value", coat.ravel())
    toes = floe._ramp((3.52 - line) * 0.85) * floe._ramp(
        (0.63 + mass * 0.41 + 0.24 * warp + 0.13 * shatter) * 2.55
    )
    toes = np.maximum(toes, 0.85 * floe._ramp((2.45 - line) * 1.45))
    streak = floe._ramp((0.75 * vein + 0.31 * warp + 0.29 * shatter + 0.31 * mass - 0.27) * 4)
    dry = edge * np.maximum(0.97 * toes, np.maximum(0.75 * chalk, 0.92 * streak))
    dry = np.maximum(dry, np.maximum(0.85 * granular, 0.70 * plates * bay))
    coat[:, active] = np.maximum(coat[:, active], dry)
    rgba[:, active, 3] = np.maximum(rgba[:, active, 3], 0.9 * dry)
    salt.data.foreach_set("value", coat.ravel())
    attr.data.foreach_set("color", rgba.ravel())
    mesh.update()
