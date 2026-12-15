"""Exercise the ice mesh and history-dependent white water without a Blender session."""

from importlib import util
from pathlib import Path
import sys
from types import SimpleNamespace as Box

import numpy as np
import pytest

SCENES = Path(__file__).resolve().parents[1] / "episodes" / "habakkuk" / "scenes"


class Data:
    """The flat float arrays used by Blender's bulk transfer API."""

    def __init__(self, value):
        self.values = np.asarray(value, np.float32).copy()
        self.data = self

    def __len__(self):
        return self.values.size // 3

    def foreach_get(self, name, dest):
        dest[:] = self.values.ravel()

    def foreach_set(self, name, src):
        self.values.ravel()[:] = src


class Attributes(dict):
    def __init__(self, size):
        super().__init__()
        self.size = size

    def new(self, key, kind, domain):
        assert domain == "POINT" and kind in ("FLOAT", "FLOAT_COLOR")
        shape = self.size if kind == "FLOAT" else (self.size, 4)
        self[key] = Data(np.zeros(shape))
        return self[key]


class Wall(dict):
    def __init__(self, attr):
        y = np.linspace(-307, 260, 580)
        z = np.array([-1, 0, 0.68, 1.17, 1.8, 2.14, 3.6, 5, 8, 10.6, 12.6, 13.71, 15.3])
        super().__init__(curve_count=len(y))
        y, z = np.meshgrid(y, z)
        x = np.full_like(y, 44.3)
        x[:, 0] = -44
        self.grid = np.stack((x, y, z), axis=-1).astype(np.float32)
        self.data = Box(
            vertices=Data(self.grid),
            attributes={attr: Data(np.full(y.shape + (4,), 0.37)), "Shelf rime": Data(np.zeros_like(y))},
            update=lambda: None,
        )


@pytest.fixture
def run(monkeypatch):
    objects = {}
    monkeypatch.setitem(sys.modules, "bpy", Box(context=Box(scene=Box(objects=objects))))
    monkeypatch.setitem(sys.modules, "scenic", Box(Shader=None))

    def module(name):
        spec = util.spec_from_file_location(name, SCENES / (name + ".py"))
        mod = util.module_from_spec(spec)
        monkeypatch.setitem(sys.modules, name, mod)
        spec.loader.exec_module(mod)
        return mod

    floe = module("floe")
    wall = Wall(floe._TINT)
    objects["Visible frozen material • illustrative section"] = wall
    return wall, module("undercut"), module("backwash"), floe._TINT


def test_ice_shelf_leaves_the_contact_ring_and_deck_in_place(run):
    wall, shape, _, tint = run
    other = Wall(tint)
    for panel in (wall, other):
        shape.weather(panel)
        before, actual = panel.grid, panel.data.vertices.values
        np.testing.assert_array_equal(before[..., 1:], actual[..., 1:])
        x, y, z = before.transpose((2, 0, 1))
        fixed = (z <= 1.17) | (z >= 13.7) | (y <= -274) | (y >= 229) | (x < 0)
        np.testing.assert_array_equal(before[fixed], actual[fixed])
        assert np.max(before[..., 0] - actual[..., 0]) > 0.5
        for attr in panel.data.attributes.values():
            assert np.isfinite(attr.values).all()
            assert 0 <= attr.values.min() < attr.values.max() <= 1
    np.testing.assert_array_equal(wall.data.vertices.values, other.data.vertices.values)


def ocean(run, probe):
    _, _, surf, _ = run
    x, y = np.meshgrid(np.linspace(37, 62, 91), np.arange(-308, 246, 3))
    vertices = np.stack((x, y, np.zeros_like(y)), axis=-1).reshape(-1, 3)
    geo = Box(vertices=Data(vertices), attributes=Attributes(len(vertices)), update=lambda: None)
    flow = surf.Return(Box(data=geo), Box(xyz=vertices, probe=probe), 0.0, 3.0)
    return flow, vertices, geo.attributes[surf.FIELD]


def test_calm_water_does_not_generate_a_bright_strip(run):
    flow, _, attr = ocean(run, lambda t, xy: np.full(len(xy), -0.15))
    flow.update(1.0)
    assert not attr.values.any()


def test_impact_decays_between_waves_and_replays_out_of_order(run):
    def wave(t, xy):
        return 1.14 * np.exp(-(((t - 0.17) / 0.295) ** 2) - ((xy[:, 1] - 52) / 21) ** 2) - 0.18

    flow, xyz, attr = ocean(run, wave)

    def read(t):
        flow.update(t)
        return attr.values.copy()

    early, middle, late = (read(t) for t in (-0.4, 0.7, 2.7))
    assert early.max() == 0
    assert middle.max() > late.max() > 0
    assert np.isfinite(middle).all() and 0 <= middle.min() < middle.max() <= 1.291
    assert not middle[(xyz[:, 0] > 57) | (xyz[:, 1] < 0)].any()
    between = read(0.7 + 0.5 / 24)
    assert 0.0 < np.max(abs(between - middle)) < 0.5
    read(0)
    np.testing.assert_array_equal(read(0.7), middle)
    read(2.1)
    np.testing.assert_array_equal(read(0.7 + 0.5 / 24), between)


@pytest.fixture
def worn(monkeypatch):
    label = "Visible frozen material • illustrative section"
    objects = {}
    monkeypatch.setitem(sys.modules, "bpy", Box(context=Box(scene=Box(objects=objects))))
    spec = util.spec_from_file_location("glaze", SCENES / "glaze.py")
    surface = util.module_from_spec(spec)
    spec.loader.exec_module(surface)

    def make():
        wall = Wall("ice")
        attrs = Attributes(len(wall.data.vertices))
        attrs.update(wall.data.attributes)
        for name in ("clefts", "chasm"):
            attrs.new(name, "FLOAT", "POINT").values[:] = 0.39
        wall.data.attributes = attrs
        objects[label] = wall
        return wall

    return surface.shore, make


def test_scallops_do_not_shift_deck_water_contact_or_back_face(worn):
    apply, make = worn
    wall = make()
    x, y, z = wall.grid.transpose(2, 0, 1)
    fixed = (z <= 0.46) | (z >= 13.75) | (y <= -285) | (y >= -185) | (x <= 43)
    apply()
    actual = wall.data.vertices.values
    np.testing.assert_array_equal(actual[..., 1:], wall.grid[..., 1:])
    np.testing.assert_array_equal(actual[fixed], wall.grid[fixed])
    assert np.isfinite(actual).all()
    delta = actual[..., 0] - x
    assert -3.5 < delta.min() < -0.48 and delta.max() < 0.5
    tint = wall.data.attributes["Worn surface"].values.reshape(x.shape + (4,))
    assert np.isfinite(tint).all() and 0 <= tint.min() < tint.max() <= 1
    assert not tint[fixed].any()
    assert (np.ptp(tint, axis=(0, 1)) > 0.25).all()
    for field in ("clefts", "chasm"):
        marks = wall.data.attributes[field].values.reshape(x.shape)
        assert (marks[fixed] == np.float32(0.39)).all()
        assert 0 <= marks.min() < 0.25


def test_shader_and_contact_stage_see_one_identical_profile(worn):
    apply, make = worn

    def snapshot(item):
        return [
            item.data.vertices.values.copy(),
            *[a.values.copy() for a in item.data.attributes.values()],
        ]

    wall = make()
    apply()
    initial = snapshot(wall)
    apply()
    second = make()
    apply()
    for old, twice, new in zip(initial, snapshot(wall), snapshot(second), strict=True):
        np.testing.assert_array_equal(old, twice)
        np.testing.assert_array_equal(old, new)


def test_scallops_require_an_exposed_side(worn):
    apply, make = worn
    wall = make()
    wall.data.vertices.values[..., 0] = -44
    with pytest.raises(ValueError, match="exposed side"):
        apply()
