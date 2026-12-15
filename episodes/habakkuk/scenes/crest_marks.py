"""Small, wind-sheared splashes seen from the approach camera.

These are directed splash events, not a fluid dynamics solver. The flight of
each group follows a ballistic arc. Source marks come from the crests in the
3.2 s ocean take. The shot-local clock permits seeking during a render.
"""

import bpy
import numpy as np
from scenic import Shader, link

# Ground position, time of release in seconds, half span, speed and phase
# gradient along the wall. The drawing at the end of the runway has two bevels.
# Signals either side of time zero overlap the first exposure.
HITS = (
    (-32.7, -303.0, -0.95, 3.66, 5.63, 0.090),
    (-15.8, -304.5, -0.245, 6.92, 6.73, 0.059),
    (32.4, -303.0, -0.503, 6.63, 7.39, 0.046),
    (45.5, -260.1, -0.635, 10.51, 6.19, 0.061),
    (45.5, -69.4, -0.668, 8.31, 7.48, 0.084),
    (45.5, -202.5, 0.24, 8.84, 6.86, 0.076),
    (-6.1, -304.7, 0.868, 4.53, 5.76, 0.063),
    (-33.8, -303.0, 1.22, 4.11, 6.12, -0.047),
    (45.5, -240.7, 1.025, 6.43, 6.06, 0.083),
    (45.5, -149.3, 1.34, 8.70, 6.63, -0.051),
    (45.5, -182.6, 1.75, 8.86, 7.19, 0.065),
    (0.3, -304.5, 1.95, 6.21, 6.55, -0.064),
)


def _smooth(x):
    a = np.clip(x, 0.0, 1.0)
    return a * a * (3 - 2 * a)


def _waterline():
    wall = next(o for o in bpy.context.scene.objects if o.name.startswith("Visible frozen material"))
    vertices = np.empty((len(wall.data.vertices), 3), np.float32)
    wall.data.vertices.foreach_get("co", vertices.ravel())
    rings = vertices.reshape((-1, wall["curve_count"], 3))
    q = rings[np.argmin(abs(rings[:, :, 2].mean(axis=1) - 0.72))]
    # Distances along the perimeter at about the waterline. Smooth out
    # single teeth without erasing the two changes in direction at each end.
    line = q[:, :2].astype(float)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line, axis=0), axis=1))]

    def sample(t):
        return np.stack([np.interp(t, s, r) for r in line.T], axis=-1)

    return line, s, sample


def _octahedra(count):
    mesh = bpy.data.meshes.new("Sea spray | suspended drops and air")
    f = np.asarray(
        [(0, 2, 4), (2, 1, 4), (1, 3, 4), (3, 0, 4), (0, 5, 2), (2, 5, 1), (1, 5, 3), (3, 5, 0)],
        np.int32,
    )
    corners = f[None] + 6 * np.arange(count, dtype="i")[:, None, None]
    mesh.vertices.add(6 * count)
    mesh.loops.add(corners.size)
    mesh.polygons.add(8 * count)
    mesh.loops.foreach_set("vertex_index", corners.ravel())
    mesh.polygons.foreach_set("loop_start", np.arange(0, corners.size, 3, dtype="i"))
    mesh.polygons.foreach_set("use_smooth", np.ones(8 * count, dtype=bool))
    g = Shader("Foam | airborne brine", (0.643, 0.796, 0.877), 0.55)
    g.set("IOR", 1.332)
    g.set("Emission Color", (0.627, 0.753, 0.835))
    g.set("Emission Strength", 0.184)
    mat = g.finish()
    mat.cycles.emission_sampling = "NONE"
    mesh.materials.append(mat)
    return link("Falling spray", mesh)


class Crests:
    def __init__(self, amount, width):
        line, s, sample = _waterline()
        rng = np.random.default_rng(3874)
        data = []
        for x, y, t, span, lift, speed in HITS:
            # Each short part of a crest produces a family of drops.
            # Preserve its gaps as the water from it spreads.
            n = round(span * amount * 37)
            copies = 9

            def plume():
                return np.repeat(rng.normal(size=n), copies)

            def small():
                return rng.normal(size=n * copies)

            u = np.repeat(rng.uniform(-1, 1, n), copies)
            shreds = np.cos(u * 9.34 + (t * 10.46 + 0.88)) * 0.20 + np.sin(u * 14.2 - 0.58) * 0.12
            offset = u * span + small() * 0.084
            strike = s[np.argmin(np.linalg.norm(line - [x, y], axis=1))] + offset
            toe = sample(strike)
            tangent = sample(strike + 1.63) - sample(strike - 1.63)
            tangent /= np.linalg.norm(tangent, axis=1)[:, None]
            normal = tangent[:, (1, 0)] * (1, -1)
            k = (0.36 + 0.64 * np.sqrt(1 - u * u)) * (1 + 0.32 * shreds)
            origin = toe + normal * (0.095 + small() * 0.11)[:, None]
            birth = t + speed * offset + 0.104 * plume() + 0.062 * small()
            power = (0.72 + 0.176 * plume() + 0.103 * small()) * lift * k
            power = np.clip(power, 2.45, 9.03)
            height = 0.33 + 0.32 * k + small() * 0.23
            lateral = (np.maximum(0.266, 0.90 + 0.49 * plume() + small() * 0.315))[:, None]
            velocity = normal * lateral + tangent * (0.43 * plume() + 0.83 * small() + 0.797)[:, None]
            radius = np.clip(0.033 * np.exp(0.31 * plume() + 0.493 * small()), 0.007, 0.106)
            radius *= width * k
            data.append(np.column_stack([origin, birth, power, height, velocity, radius, small()]))
        field = np.concatenate(data)
        self.xy = field[:, :2]
        self.time, self.speed, self.z = field[:, 2:5].T
        self.velocity = field[:, 5:7]
        self.radius, self.flutter = field[:, 7:].T
        self.offset = np.array(
            [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1.35], [0, 0, -1.35]]
        )
        self.obj = _octahedra(len(field))
        self.update(0, True)

    def update(self, t, first=False):
        age = t - self.time
        h = np.clip(age, 0, 1.86)
        # Drag moves the finest foam downwind faster than the wet clumps.
        drag = np.clip(0.82 + self.flutter * 0.064 - self.radius * 3.35, 0.31, 1.16)
        xy = self.xy + self.velocity * h[:, None] + (drag * h * h)[:, None] * (0.85, 0.51)
        z = self.z + h * (self.speed - 4.905 * h)
        size = self.radius * _smooth(age / 0.104) * _smooth((1.85 - age) / 0.63)
        size *= np.clip(1.21 - 0.155 * z, 0.348, 1)
        c = np.column_stack([xy, z])
        # Collapse each drop in place at the ends of its arc. Parking it
        # far below the surface would create long false shutter streaks.
        pts = c[:, None, :] + self.offset * size[:, None, None]
        mesh = self.obj.data
        mesh.vertices.foreach_set("co", np.ascontiguousarray(pts, "f").ravel())
        mesh.update(calc_edges=first)
