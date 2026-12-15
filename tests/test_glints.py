"""One-frame exposure changes at native resolution, including a travelling edge."""

import numpy as np
import pytest

from studio import glints


def test_scale_and_bounds():
    assert glints.dimensions(2160, 3840) == (8, 64, 205)
    assert glints.dimensions(1920, 1080) == (4, 32, 103)
    assert glints.bounds(0, 35, 20, 200, 200) == (0, 25, 20, 45)
    assert glints.bounds(199, 199, 20, 200, 200) == (180, 180, 200, 200)
    with pytest.raises(ValueError):
        glints.dimensions(127, 200)


def canvas(value=80):
    return np.full((432, 256), value, np.uint8)


@pytest.mark.parametrize(
    "before,centre,after,excess",
    [
        (170, 0, 120, 110),
        (15, 195, 30, 155),
        (7, 240, 255, 0),
        (80, 80, 80, 0),
        (80, 90, 80, 0),
        (80, 91, 80, 1),
    ],
)
def test_dark_bright_and_monotone(before, centre, after, excess):
    result = glints.examine(*(canvas(x) for x in (before, centre, after)))
    assert result["mean"] == excess
    assert result["count"] == (432 * 256 if excess else 0)
    assert result["match"] is None


@pytest.mark.parametrize("x,y", [(0, 0), (248, 424), (129, 33)])
def test_every_patch_can_win_even_at_the_edge(x, y):
    mid = canvas()
    mid[y : y + 8, x : x + 8] = 155
    result = glints.examine(canvas(), mid, canvas())
    assert result["box"] == [x, y, x + 8, y + 8]
    assert result["mean"] == 65 and result["peak"] == 75 and result["count"] == 64


def test_odd_window_reaches_lower_corner():
    x = np.zeros((313, 311), np.uint8)
    y = x.copy()
    y[-9:, -9:] = 244
    result = glints.examine(x, y, x)
    assert result["box"] == [302, 304, 311, 313]
    assert result["mean"] == 234


def test_one_pixel_change():
    mid = canvas()
    mid[305, 26] = 250
    result = glints.examine(canvas(), mid, canvas())
    assert result["peak_xy"] == [26, 305] and result["mean"] == 2.5
    assert result["match"] is None


def object_at(offset):
    out = canvas()
    out[184:196, 120 + offset : 132 + offset] = 198
    out[185:187, 120 + offset : 122 + offset] = 155
    return out


def test_coherent_translation_and_a_jump_back():
    result = glints.examine(object_at(-15), object_at(0), object_at(15))
    assert result["mean"] > 100
    assert [d["dx"] for d in result["match"]["offsets"]] == [-15, 15]
    assert result["match"]["mean"] == 0
    result = glints.examine(object_at(15), object_at(0), object_at(15))
    assert result["mean"] > 100 and result["match"] is None


def test_change_in_both_neighbourhoods_is_required():
    b = object_at(0)
    assert glints.examine(b, b, canvas())["mean"] == 0
    assert glints.examine(canvas(), b, b)["mean"] == 0
    assert glints.examine(object_at(-1), b, object_at(1))["mean"] == 0


@pytest.mark.parametrize(
    "bad", [None, np.zeros((432, 256, 3), np.uint8), np.zeros((432, 256), np.float32), canvas()[:-1]]
)
def test_bad_gray_image(bad):
    with pytest.raises(ValueError, match="matching byte"):
        glints.examine(canvas(), bad, canvas())


def test_short_and_broken_sequences():
    rgb = np.repeat(canvas()[..., None], 3, axis=2)
    section = dict(start=12, end=14, source_in=7, shot="rain")
    row, pictures = glints.one_section(iter([rgb, rgb]), section, (256, 432))
    assert row["best"] is None and row["probes"] == [] and pictures is None
    with pytest.raises(ValueError, match="13"):
        glints.one_section(iter([rgb]), section, (256, 432))


def test_priority_uses_translated_fixed_difference_bound():
    anchor = canvas()
    anchor[97:116, 131:151] = 117
    # Hold the final translated position for another frame. A feature disappearing
    # at speed has no match in the last neighbour and deserves its own inspection.
    frames = [object_at(-15), object_at(0), object_at(15), object_at(15), anchor, canvas()]
    rgb = iter(np.repeat(x[..., None], 3, axis=2) for x in frames)
    info = dict(start=98, end=104, source_in=120, shot="plane")
    row, tile = glints.one_section(rgb, info, (256, 432))
    first = row["probes"][0]
    assert first["frame"] == 99 and first["local_blender"] == 122
    assert first["mean"] > 100 and first["priority"] == 0
    assert row["best"]["frame"] == 102 and row["best"]["priority"] == 27
    assert len(tile["strip"]) == 3 and all(
        img.startswith("data:image/jpeg;base64,") for img in tile["strip"]
    )


def test_disappearance_does_not_suppress_a_possible_glitch():
    row = glints.examine(object_at(0), object_at(15), canvas())
    assert row["mean"] > 100 and row["match"] is None
