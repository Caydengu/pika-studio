import os
import pytest
from PIL import Image
from studio.mask_check import names, failures, run
from studio.project import Episode


def test_literal_attribute_protocol(tmp_path):
    (tmp_path / "deck.py").write_text(
        "g.attribute('foam')\ng.attribute('swash','Vector')\na.attribute_name = 'Rust'\ng.attribute(variable)\n"
    )
    assert names(tmp_path) == {"Rust": "Fac", "foam": "Fac", "swash": "Vector"}


def test_white_and_black_controls(tmp_path):
    target = Image.new("RGB", (72, 48), "black")
    target.paste("white", (0, 0, 48, 24))
    target.paste("white", (0, 24, 24, 48))
    path = tmp_path / "mask.png"
    target.save(path)
    assert failures(path, ["stuck", "good", "absent"]) == ["stuck", "absent"]


@pytest.mark.skipif(os.getenv("PIKA_TEST_BLENDER") != "1", reason="Opt into CPU shading")
def test_pilot_surface_masks(tmp_path):
    masks = names(Episode("habakkuk").home / "scenes")
    assert masks["surge_swash"] == "Vector" and "mass" in masks
    assert run(masks, tmp_path) == []
