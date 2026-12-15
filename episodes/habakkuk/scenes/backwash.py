"""Delayed surface foam from a history of steep waves along the exposed side."""

import bpy
import numpy as np
from scenic import Shader

FIELD = "Wash | entrained air"


def _ramp(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Return:
    """Measure local heights once and evaluate residual foam at arbitrary times."""

    def __init__(self, sea, surface, epoch, seconds):
        self.sea, self.surface = sea, surface
        self.field = np.zeros(len(sea.data.vertices), "f")
        sea.data.attributes.new(FIELD, "FLOAT", "POINT")
        # The main run-up model covers the stern. This strip runs along
        # the straight side. Find the toe on the actual mesh.
        obj = bpy.context.scene.objects["Visible frozen material • illustrative section"]
        n = obj["curve_count"]
        grid = np.empty((len(obj.data.vertices) // n, n, 3), "f")
        obj.data.vertices.foreach_get("co", grid.ravel())
        row = np.argmin(abs(grid[:, :, 2].mean(1) - 0.68))
        root = grid[row - 1 : row + 2].mean(0)
        root = root[(grid[-1, :, 0] > 43.6) & (grid[-1, :, 1] > -292) & (grid[-1, :, 1] < 233)]
        root = root[np.argsort(root[:, 1])]
        self.y = np.arange(-290, 232.1, 0.4)
        self.wall = np.interp(self.y, root[:, 1], root[:, 0])
        # Measure the rise at each contact, independent of playback order.
        dt = 0.125
        self.origin = -6.0
        self.delta = dt
        xy = np.column_stack([self.wall + 0.62, self.y])
        sample = np.arange(self.origin, seconds + 0.667, dt)
        z = np.stack([surface.probe(epoch + t, xy) for t in sample])
        slope = np.gradient(z, dt, axis=0)
        burst = _ramp((z + 0.04) / 0.73) * _ramp((slope + 0.02) / 1.24)
        # White water peaks just after impact, then hangs behind the
        # moving wave. This is a visual model without feedback into the FFT.
        self.hit = burst
        self.lather = burst.copy()
        for i in range(1, len(z)):
            fading = self.lather[i - 1] * np.exp(-dt / 1.317)
            self.lather[i] = np.maximum(burst[i], fading)
        x, y, _ = surface.xyz.T
        self.idx = np.flatnonzero((x > 37) & (x < 62) & (y > -299) & (y < 243))
        self.update(0)

    def sample(self, data, y, t):
        u = np.clip((y - self.y[0]) / 0.4, 0, len(self.y) - 1.01)
        v = np.clip((t - self.origin) / self.delta, 0, len(data) - 1.01)
        i, j = u.astype("i"), v.astype("i")
        u, v = u - i, v - j
        a = data[j, i] * (1 - u) + data[j, i + 1] * u
        b = data[j + 1, i] * (1 - u) + data[j + 1, i + 1] * u
        return a * (1 - v) + b * v

    def update(self, t):
        x, y, _ = self.surface.xyz[self.idx].T
        d = x - np.interp(y, self.y, self.wall)
        shear = np.sin(y * 0.767 + x * 0.22 - t * 1.52) + 0.73 * np.cos(x * 1.48 - y * 0.37 - t * 1.19)
        gap = np.maximum(0, d + 0.46 * shear - 0.26)
        age = gap / 2.872
        up = self.sample(self.hit, y - 0.35 * gap, t - 0.18 - age * 0.55)
        trail = self.sample(self.lather, y + 0.43 * shear - 0.89 * age, t - 0.36 - age)
        fade = np.exp(-0.113 * gap) * _ramp((10 - gap) / 4)
        band = _ramp((y + 290) / 12) * _ramp((232 - y) / 24) * _ramp((d + 3.24) / 1.36)
        spent = trail * (0.83 + 0.14 * shear)
        self.field[self.idx] = fade * band * np.minimum(1.29, 1.23 * spent + up * 1.24)
        self.sea.data.attributes[FIELD].data.foreach_set("value", self.field)
        self.sea.data.update()


def material():
    g = Shader.__new__(Shader)
    g.mat = bpy.data.materials["Atlantic | white water"]
    g.t = g.mat.node_tree
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_MATERIAL")
    g.bs = next(n for n in g.t.nodes if n.type == "BSDF_PRINCIPLED")
    tint = g.bs.inputs["Base Color"].links[0].from_node
    master = tint.inputs[0].links[0].from_socket
    gloss = g.bs.inputs["Roughness"].links[0].from_socket
    p = g.shift(g.pos(), (1.39, 0.69, 0))
    intensity = g.attribute(FIELD)
    patch = g.noise(g.vec("MULTIPLY", p, (0.74, 0.52, 0.86)), 0.68, 4.33, 0.63, 0.85)
    fray = g.noise(p, 2.8, 4.62, 0.56, 0.44)
    edge = g.range(g.ab(g.sub(patch, 0.577)), 0.005, 0.051, 0.79, 0.01)
    bubbles = g.range(g.add(g.mul(patch, 0.71), g.mul(fray, 0.29)), 0.512, 0.641, 0, 1)
    veil = g.mul(g.range(fray, 0.39, 0.653, 0.14, 1), edge)
    holes = g.mx(veil, bubbles)
    # Fine cells collect on one shoulder of a moving sheet.
    void = g.noise(g.vec("MULTIPLY", p, (1.52, 0.84, 0.69)), 1.92, 3.18, 0.59, 0.743)
    lace = g.range(g.ab(g.sub(void, 0.558)), 0.006, 0.067, 0.952, 0.036)
    web = g.mx(
        g.mul(lace, g.range(patch, 0.37, 0.591, 0.31, 0.93)), g.range(void, 0.58, 0.70, 0.012, 0.98)
    )
    thick = g.mul(g.range(intensity, 0.114, 0.82, 0.00, 0.81), g.range(void, 0.393, 0.642, 0.094, 0.962))
    aerated = g.add(
        thick, g.mul(g.mx(holes, g.mul(0.967, web)), g.range(intensity, 0.014, 0.42, 0.02, 1.16))
    )
    splash = g.mn(1, g.mul(g.range(intensity, 0.0, 0.128, 0, 1), aerated))
    g.feed(tint, 0, g.mx(splash, master))
    # Fine bubbles in the wash throw some skylight back at a
    # shallow viewing angle even on the shaded side of the ship.
    addon = g.mul(splash, g.add(0.049, g.add(g.mul(0.146, web), g.mul(0.132, fray))))
    diffuse = g.bs.inputs["Emission Color"]
    strength = g.bs.inputs["Emission Strength"]
    shelf = g.mix((0, 0, 0), tuple(diffuse.default_value), strength.links[0].from_socket)
    scatter = g.mix((0, 0, 0), (0.78, 0.87, 0.94), addon)
    g.t.links.remove(strength.links[0])
    g.set("Emission Color", g.vec("ADD", shelf, scatter))
    g.set("Emission Strength", 1.0)
    g.set("Roughness", g.mn(0.665, g.add(gloss, g.mul(splash, 0.382))))
    # The foamy film breaks the specular reflection.
    for name, gain in [("Coat Weight", 0.55), ("Specular IOR Level", 0.49)]:
        old = g.bs.inputs[name]
        use = old.links[0].from_socket if old.is_linked else old.default_value
        g.set(name, g.mul(use, g.sub(1, g.mul(gain, splash))))
    g.finish()
