"""Long range. A civilian transport clears a layer of scud above a merchant crossing.

The wind moves in world space across the track.
Placement and weather are illustrative. Distances are metres.
"""

import sys
from math import atan2, cos, pi, radians, sin

import bpy
import cloudbank
import passage
import water
from airliner import build_airliner
from apron import turn_props
from scenic import Shader, V, dolly, linear, move, xyz_mesh
from steamer import build_steamer


def _track(sc):
    plane = build_airliner("Above the crossing", flying=True)
    cameras, looks, loc, rot, tilts = [], [], [], [], []
    # Integrate a gentle bank along the flight path. The small-angle lateral
    # acceleration is g times the bank angle. Keep both end points on x=287.
    duration = (sc.frame_end - 1) * sc.render.fps_base / sc.render.fps
    accel = 9.81 * duration**2
    freq = 1.2 * pi

    def drift(u):
        return accel * (-0.068 * u * u + 0.216 * (u / freq - sin(freq * u) / freq**2))

    initial = -drift(1.0)
    for i in range(sc.frame_end):
        u = i / (sc.frame_end - 1)
        p = V(
            (
                287 + drift(u) + u * initial,
                -160 + 321 * u,
                435 + 5 * u + 0.73 * sin(pi * u),
            )
        )
        dx = initial + accel * (-0.136 * u + 0.216 * (1 - cos(freq * u)) / freq)
        loc.append(p)
        rot.append(
            (
                0.024 + 0.009 * cos(2 * pi * u),
                -0.136 + 0.216 * sin(freq * u),
                -atan2(dx, 321),
            )
        )
        # Lift through the scud, then ease back toward the tail. The camera
        # passes its widest lateral offset before the merchant crosses beneath.
        t = 1 - u
        diff = (
            V((32, -58, 12)) * t**4
            + V((41, -44.5, 37)) * (4 * u * t**3)
            + V((48, -37, 54)) * (6 * u**2 * t**2)
            + V((36, -55, 50)) * (4 * u**3 * t)
            + V((26, -62, 60)) * u**4
        )
        cam = p + diff
        cam.z += 0.23 * sin(11 * u) + 0.09 * cos(18 * u)
        forward = (p - cam).normalized()
        right = forward.cross(V((0, 0, 1))).normalized()
        up = right.cross(forward)
        y = 0.483 - 0.185 * u * u * (3 - 2 * u) - 0.013 * sin(2.9 * pi * u)
        x = -0.038 + 0.10 * u * u * (3 - 2 * u) - 0.022 * sin(1.3 * pi * u) + 0.006 * sin(4.25 * pi * u)
        looks.append(p + ((y - 0.5) * up - 0.5625 * x * right) * diff.length * 36 / 40)
        cameras.append(cam)
        tilts.append(radians(-1.1 + 2.4 * sin(1.37 * pi * u)))
    move(plane, "location", loc)
    move(plane, "rotation_euler", rot)
    turn_props(plane, 0.0, 0.13)
    dolly("Over the crossing", cameras, looks, 40.0, 5.6, focus=loc, bank=tilts)


def _horizon(mat):
    # The long reflection reaches the flat horizon extension. Add two scales
    # of rolling normals, gently increasing beyond the spectral mesh.
    g = Shader.__new__(Shader)
    g.mat = mat
    g.t = mat.node_tree
    g.out = next(n for n in g.t.nodes if n.type == "OUTPUT_MATERIAL")
    g.bs = next(n for n in g.t.nodes if n.type == "BSDF_PRINCIPLED")
    r = g.bs.inputs["Roughness"].links[0].from_socket
    n = g.bs.inputs["Normal"].links[0].from_socket
    p = g.shift(g.pos(), (4.2, 0.9, 0.0))
    slopes = g.noise(g.vec("MULTIPLY", p, (0.45, 1.2, 1.0)), 0.051, 2.7, 0.59, 0.16)
    slant = g.noise(g.vec("MULTIPLY", p, (1.35, 0.63, 1.0)), 0.025, 2.8, 0.54, 0.23)
    x, y, _ = g.xyz(p)
    fade = g.range(g.mx(g.ab(x), g.ab(y)), 925, 1570)
    m = g.node("Bump")
    g.feed(m, "Normal", n)
    g.feed(m, "Strength", 0.84)
    g.feed(m, "Distance", g.mul(2.6, fade))
    g.feed(m, "Height", g.add(slopes, g.mul(0.85, slant)))
    g.set("Normal", m.outputs[0])
    g.set("Roughness", g.add(r, g.mul(0.02, fade)))
    g.finish()


def _aerial(fleet):
    g = Shader("Atlantic | Through the break")
    g.set("IOR", 1.337)
    p = g.pos()
    waves = g.shift(p, (1.23, 0.52, 0))
    ridges = g.noise(g.vec("MULTIPLY", waves, (1.7, 0.7, 1)), 0.071, 3, 0.55)
    chop = g.noise(g.vec("MULTIPLY", waves, (0.68, 1.64, 1)), 0.54, 2.5, 0.57)
    lace = g.noise(g.vec("MULTIPLY", waves, (0.81, 1.44, 1)), 1.11, 2, 0.59)
    bands = g.noise(g.vec("MULTIPLY", p, (0.52, 1.98, 1)), 0.014, 2.5, 0.56)
    upwind = g.range(bands, 0.32, 0.65)
    # Let the turbulent wake break into islands of foam as it ages. The
    # noise drifts with the surface while the envelope follows the stern.
    cross = g.noise(g.vec("MULTIPLY", waves, (1.6, 0.72, 1)), 0.045, 3.4, 0.6, 0.55)
    rip = g.range(g.add(cross, g.mul(0.53, bands)), 0.666, 0.90, 0.05, 1.0)
    lane = 0
    for ship, length, peak in zip(fleet, (195, 225, 140, 136), (0.96, 0.74, 0.68, 0.51)):
        tc = g.node("TexCoord")
        tc.object = ship
        x, y, _ = g.xyz(tc.outputs["Object"])
        r = g.range(y, 55, -353, 12, 46)
        crest = g.range(g.ab(x), g.mul(0.78, r), g.mul(1.46, r), 1, 0)
        gate = g.mul(g.range(y, 75, 52), g.range(y, -367, -228))
        fresh = g.range(y, -length, -67, 0.0, peak)
        lane = g.mx(lane, g.mul(g.mul(crest, gate), fresh))
    seafoam = g.attribute("foam")
    patch = g.mul(g.range(bands, 0.36, 0.67, 0.30, 0.78), g.add(0.16, rip))
    foam = g.mul(seafoam, g.add(patch, g.mul(lane, g.sub(0.99, patch))))
    bubbles = g.add(g.mul(chop, 0.50), g.mul(lace, 0.50))
    # Intermittent, drifting ribbons survive even at a distance. Damp the
    # second wake so the two long streaks never resolve as a matched pair.
    rill = g.noise(g.vec("MULTIPLY", waves, (0.36, 0.155, 1)), 0.335, 3, 0.57, 0.418)
    thin = g.range(g.add(g.mul(0.45, cross), rill), 0.58, 0.842, 0.38, 1.10)
    foam = g.mul(foam, g.mul(thin, g.range(bubbles, 0.28, 0.67, 0.10, 1.16)))
    foam = g.range(foam, 0.056, 0.74)
    dark = g.mix((0.0042, 0.014, 0.024), (0.008, 0.038, 0.057), upwind)
    g.set("Base Color", g.mix(dark, (0.76, 0.86, 0.88), foam))
    g.set("Roughness", g.add(g.range(chop, 0.31, 0.68, 0.06, 0.135), g.mul(foam, 0.39)))
    relief = g.add(g.mul(3.5, ridges), g.add(chop, g.mul(0.78, lace)))
    g.bump(relief, 0.158, 0.68)
    return g.finish()


def _livery(ship, i):
    # Object material slots keep the steelwork and rigging instanced. At this
    # height it's mainly the deck, hatch covers and bridge roofs we can read.
    if i == 0:
        return
    tints = {
        "salt paint": ((0.7, 0.74, 0.79), (1.22, 1.14, 0.92), (1.31, 1.35, 1.42)),
        "oiled canvas": ((0.5, 0.71, 0.8), (1.66, 1.35, 1.21), (1.53, 0.73, 0.51)),
        "weathered deck": ((0.71, 0.8, 0.85), (1.28, 1.24, 1.1), (0.68, 0.79, 0.96)),
        "yellow ochre": ((0.65, 0.71, 1.0), (0.5, 0.67, 0.88), (1.15, 0.65, 0.64)),
    }
    for slot in ship.children[0].material_slots:
        label = slot.material.name.removeprefix("Merchant • ")
        if label not in tints:
            continue
        variant = slot.material.copy()
        ramp = next(n for n in variant.node_tree.nodes if n.type == "VALTORGB")
        for key in ramp.color_ramp.elements:
            key.color = (*[v * d for v, d in zip(key.color, tints[label][i - 1])], 1.0)
        slot.link = "OBJECT"
        slot.material = variant


def _crossing(sc, resolution):
    fleet = []
    for i, (x, y, angle, size) in enumerate(
        (
            (100.76, 360.84, -8.5, 1.085),
            (-262.35, 315.37, 6.6, 0.93),
            (-398.21, 596.08, -9.4, 0.835),
            (275.82, 225.54, 7.4, 0.99),
        )
    ):
        ship = build_steamer(f"Crossing {i + 1:02d}")
        _livery(ship, i)
        ship.scale = (size,) * 3
        yaw = ship.rotation_euler.z = radians(angle)
        speed = V((-sin(yaw), cos(yaw), 0)) * (5.7, 5.35, 5.45, 5.86)[i]
        for k in (-1, sc.frame_end + 2):
            ship.location = V((x, y, 0)) + speed * ((k - 1) * sc.render.fps_base / sc.render.fps)
            ship.keyframe_insert("location", frame=k)
        linear(ship)
        # The plume is parented. Rotate the apparent wind into hull space.
        plume = passage.plume(
            f"Coal haze {i:02d}",
            ship,
            strength=(0.50, 0.31, 0.68, 0.43)[i],
            wind=(8.7 * cos(yaw) + 4.0 * sin(yaw), 4.0 * cos(yaw) - 8.7 * sin(yaw) - speed.length),
            scale=1.33 + 0.2 * cos(i),
            offset=31 * i + 89.0,
        )
        material = plume.active_material
        material.cycles.volume_step_rate = 1.65
        smoke = next(n for n in material.node_tree.nodes if n.type == "PRINCIPLED_VOLUME")
        smoke.inputs["Color"].default_value = (0.31, 0.32, 0.34, 1)
        smoke.inputs["Anisotropy"].default_value = 0.11
        fleet.append(ship)
    # Small warm points on the masts and bridge remain visible from the air.
    for name, mult in (("inner cabin", 4.0), ("incandescent", 3.8), ("lamp", 1.7)):
        mat = bpy.data.materials.get("Merchant • " + name)
        if mat:
            node = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            node.inputs["Emission Strength"].default_value *= mult
    if sys.platform.startswith("linux"):
        from swell import build_sea, couple_ship
        from wash import ship_wakes

        sea = build_sea(size=1850.0, resolution=resolution, height=2.87, start_time=33.91, wind=12.4)
        ship_wakes(sea, fleet)
        sea.data.materials.append(_aerial(fleet))
        # Keep the moving water. Subpixel surface motion during the exposure
        # is negligible at this height compared with the moving camera.
        sea.cycles.use_deform_motion = False
        couple_ship(sea, fleet)
        _horizon(water.extend(1850.0).active_material)
    else:
        water.atlantic(
            fleet,
            size=1850.0,
            height=2.87,
            resolution=resolution,
            t=33.91,
            engine="native",
        )


def _mist(tag, density):
    # The scud screening the low sun has a denser core and cooler base.
    g = Shader("Cloud | " + tag)
    g.t.nodes.remove(g.bs)
    x, y, z = g.xyz(g.node("TexCoord").outputs["Generated"])
    u, v = [g.sub(g.mul(2, a), 1) for a in (x, y)]
    p = g.combine(g.sub(g.mul(u, 1.8), g.mul(z, 0.63)), g.mul(v, 2.5), g.mul(z, 1.6))
    p = g.vec("ADD", p, (3.71, 11.0, 3.0))
    field = g.noise(p, 1.21, 5.0, 0.626, 0.15)
    footprint = g.add(g.mul(u, u), g.mul(v, v))
    fringe = g.mul(g.range(footprint, 0.4, 1.0), 0.19)
    cap = g.mul(g.mul(z, z), 0.19)
    bottom = g.mul(g.range(z, 0.24, 0.01), 0.17)
    raised = g.sub(field, g.add(g.add(cap, bottom), fringe))
    edge = g.range(raised, 0.349, 0.507)
    fade = g.mul(
        g.range(footprint, 0.84, 0.999, 1.0, 0.0),
        g.mul(g.range(z, 0, 0.12), g.range(z, 0.8, 1, 1, 0)),
    )
    fog = g.node("VolumeScatter")
    g.feed(fog, "Density", g.mul(g.mul(g.mul(edge, edge), fade), density))
    g.feed(fog, "Anisotropy", 0.28)
    g.feed(
        fog,
        "Color",
        g.mix((0.57, 0.72, 0.90), (0.99, 0.995, 1.0), g.range(z, 0.14, 0.51)),
    )
    g.feed(g.out, "Volume", fog.outputs[0])
    mat = g.finish()
    mat.cycles.volume_step_rate = 3.3
    mat.cycles.volume_sampling = "DISTANCE"
    return mat


def _weather(sc):
    travel = V((8.7, 4.0, 0.0)) * (sc.frame_end - 1) * sc.render.fps_base / sc.render.fps
    faces = [(0, 3, 2, 1), (4, 5, 6, 7)] + [(i, (i + 1) % 4, (i + 1) % 4 + 4, i + 4) for i in range(4)]
    for tag, centre, radii, density, seed in (
        ("Shelf", (-520, 1140, 260), (690, 540, 278), 0.013, 1.31),
        ("Passage", (176, -35, 371), (147, 113, 67), 0.026, 2.91),
        ("Astern", (318, 243, 324), (77, 116, 74), 0.023, 4.99),
        ("Gust", (296, -88, 439), (74, 42, 43), 0.059, 2.39),
        ("Whorl", (284, -83, 454), (42, 31, 31), 0.062, 4.52),
        # Up-sun of the aircraft. Its shadow crosses the wings in the
        # middle of the climb, opening back into warm light by the cut.
        ("Fray", (70, 256, 481), (95, 61, 50), 0.066, None),
        ("Hollow", (14, 419, 287), (168, 140, 79), 0.017, 2.21),
        ("Shore", (241, 267, 394), (59, 77, 80), 0.014, 6.08),
        ("Veil", (216, 86, 447), (39, 41, 34), 0.058, 7.84),
        ("Low haar", (-266, 510, 324), (345, 326, 144), 0.028, None),
    ):
        verts = [
            (x * radii[0], y * radii[1], z * radii[2])
            for z in (-1, 1)
            for x, y in [(-1, -1), (1, -1), (1, 1), (-1, 1)]
        ]
        mat = _mist(tag, density) if seed is None else cloudbank._vapour(tag, density, seed, 3.1)
        ob = xyz_mesh("Scud | " + tag, verts, faces, mat)
        ob.display_type = "WIRE"
        move(ob, "location", [centre, V(centre) + travel])


def wings(sc, resolution=652):
    water.horizon(sc, sky="dusk", az=130.0, altitude=8.2, strength=2.57, fill=0.36)
    water.air(sc, depth=5750, glow=0.083)
    _crossing(sc, resolution)
    _weather(sc)
    _track(sc)
    water.surface_haze(sc, depth=5750.0)
    # Camera-only haze on the fleet must not turn every hull into a mesh light.
    for mat in bpy.data.materials:
        if mat.name.startswith("Merchant •"):
            mat.cycles.emission_sampling = "NONE"
