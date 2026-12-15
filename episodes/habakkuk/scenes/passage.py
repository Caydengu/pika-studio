"""Illustrative North Atlantic crossing. Wind, moving ships and smoke share a clock."""

from math import radians, sin, cos, atan2
import bpy
import water
from scenic import V, Batch, Shader, linear
from steamer import build_steamer, FUNNEL_OUTLET


def plume(
    name,
    root=None,
    source=FUNNEL_OUTLET,
    wind=(10.5, 1.4),
    scale=1.0,
    strength=0.11,
    offset=0.0,
    steam=False,
):
    """A plume expands from the funnel and dissolves into the crosswind."""
    g = Shader(name)
    g.t.nodes.remove(g.bs)
    p = g.node("TexCoord").outputs["Object"]
    x, y, z = g.xyz(p)
    dx = g.mx(x, 0.0)
    rise = g.mul(1.87, g.math("SQRT", dx))
    # Wind motion is fast at the lip and broad further downstream.
    q = g.shift(g.vec("ADD", p, (offset, 0, offset * 0.5)), (10.3, 0.02, 1.18))
    trail = g.noise(q, 0.167, 4.5, 0.649, 0.37)
    billow = g.noise(g.vec("MULTIPLY", q, (0.72, 1.1, 1.25)), 0.082, 4.1, 0.569, 0.22)
    drift = g.mul(g.sub(billow, 0.5), g.range(dx, 1.5, 68.0, 0.61, 16.4))
    spread = g.add(1.07, g.mul(dx, 0.155))
    X = g.math("DIVIDE", g.sub(y, drift), spread)
    h = g.sub(g.sub(z, rise), g.mul(drift, 0.65))
    Z = g.math("DIVIDE", h, spread)
    r = g.add(g.mul(X, X), g.mul(Z, Z))
    curl = g.add(g.mul(g.sub(trail, 0.50), 1.82), g.mul(g.sub(billow, 0.5), 0.74))
    fall = g.range(g.sub(r, curl), 0.01, 1.49, 1.0, 0.0)
    envelope = g.mul(g.range(x, -0.15, 0.18), g.mul(g.range(z, -0.05, 0.28), g.range(x, 26, 92, 1, 0)))
    density = g.mul(strength, g.mul(envelope, g.mul(fall, g.math("DIVIDE", 1.0, g.mul(spread, spread)))))
    fill = g.node("VolumePrincipled")
    g.feed(fill, "Density", g.mul(density, g.range(trail, 0.23, 0.79, 0.37, 1.5)))
    g.feed(fill, "Anisotropy", 0.32)
    g.feed(fill, "Color", (0.84, 0.864, 0.83) if steam else (0.133, 0.123, 0.108))
    g.feed(g.out, "Volume", fill.outputs[0])
    mat = g.finish()
    mat.cycles.volume_step_rate = 0.63
    b = Batch()
    b.box((45, 0, 19), (96, 56, 40), mat)
    box = b.obj(name)
    box.location = source
    box.rotation_euler.z = atan2(wind[1], wind[0])
    box.scale = (scale, scale, scale)
    if root is not None:
        box.parent = root
    box.display_type = "WIRE"
    return box


# Vessels remain scattered at different depths and slightly different bearings.
VIEWS = [
    (0.0, 0.0, 0.0, 1.0),
    (-222.0, -163.0, -4.4, 0.87),
    (185.0, -315.0, 1.2, 0.93),
    (-371.0, 226.0, 3.12, 1.08),
    (272.0, 124.0, -2.26, 1.05),
    (470.0, -321.0, -2.87, 0.87),
    (-556.0, -182.0, 4.4, 0.93),
    (-31.0, -418.0, -1.78, 1.04),
]


def traffic(clock=0.0, count=8, smoke=True):
    sc = bpy.context.scene
    vessels = []
    for i, (x, y, angle, size) in enumerate(VIEWS[:count]):
        ship = build_steamer(f"Steamship {i + 1:02d}")
        ship.scale = (size, size, size)
        yaw = radians(angle)
        ship.rotation_euler.z = yaw
        start = V((x, y, 0))
        speed = V((-sin(yaw), cos(yaw), 0)) * 5.54
        for f in [-1, sc.frame_end + 2]:
            ship.location = start + speed * (clock + (f - 1) / sc.render.fps)
            ship.keyframe_insert("location", frame=f)
        linear(ship)
        if i:
            for slot in ship.children[0].material_slots:
                if "coal blue paint" in slot.material.name or "warm ivory" in slot.material.name:
                    m = slot.material.copy()
                    m.name = "Hull variation %02d" % i
                    ramp = next(n for n in m.node_tree.nodes if n.type == "VALTORGB")
                    for key in ramp.color_ramp.elements:
                        tint = [
                            (0.89, 0.76, 0.59),
                            (0.72, 0.73, 0.82),
                            (1.25, 1.12, 0.99),
                            (1.28, 0.91, 0.84),
                            (0.72, 0.91, 0.84),
                        ][i % 5]
                        key.color = (*[v * d for v, d in zip(key.color, tint)], 1.0)
                    slot.link = "OBJECT"
                    slot.material = m
        if smoke:
            plume("Coal haze %d" % i, ship, strength=0.437 if i != 3 else 0.285, offset=31 * i + 89.0)
        vessels.append(ship)
    return vessels


def crossing(clock=0.0, resolution=1130, height=2.87, smoke=True, engine="swell"):
    ships = traffic(clock, smoke=smoke)
    water_mesh = water.atlantic(
        ships, False, t=6.34 + clock, size=2480.0, height=height, resolution=resolution, engine=engine
    )
    if engine == "swell":
        from swell import couple_ship

        couple_ship(water_mesh, ships)
    return ships, water_mesh
