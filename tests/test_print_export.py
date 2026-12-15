from binascii import crc32
from struct import pack

import cv2
import numpy as np
import pytest
from PIL import Image, PngImagePlugin

from studio.print_export import _scan, export
from studio.project import digest


def _chunk(tag, body):
    return pack(">I", len(body)) + tag + body + pack(">I", crc32(tag + body))


def _insert(path, addition):
    raw = path.read_bytes()
    idx = raw.index(b"IDAT") - 4
    path.write_bytes(raw[:idx] + addition + raw[idx:])


def test_drop_paths_preserve_color_and_raw_16_bit_values(tmp_path):
    original = tmp_path / "camera.png"
    out = tmp_path / "out" / "cover.png"
    values = np.random.default_rng(94).integers(0, 65536, (42, 86, 4), np.uint16)
    assert cv2.imwrite(str(original), values)
    _insert(
        original,
        _chunk(b"gAMA", pack(">I", 45455))
        + _chunk(b"tEXt", b"File\x00/private/test.blend")
        + 2 * _chunk(b"eXIf", b"metadata"),
    )
    before = digest(original)
    info = export(original, out)
    assert info["bits"] == 16 and info["size"] == (86, 42)
    assert _scan(out)[1] == 0 and info["removed"] == 3
    assert info["source_sha256"] == before == digest(original)
    assert info["sha256"] == digest(out) and _scan(out)[0] == _scan(original)[0]
    assert b"gAMA" in out.read_bytes() and b"/private/" not in out.read_bytes()
    np.testing.assert_array_equal(values, cv2.imread(str(out), cv2.IMREAD_UNCHANGED))
    with pytest.raises(ValueError, match="unused"):
        export(original, out)
    with pytest.raises(ValueError, match="unused"):
        export(original, original)


def test_8_bit_metadata(tmp_path):
    src = tmp_path / "shot.png"
    dst = tmp_path / "proof.png"
    info = PngImagePlugin.PngInfo()
    info.add_itxt("Station", "Render desk")
    info.add_text("Comment", "Host", zip=True)
    image = Image.new("RGB", (18, 14), "#81908f")
    image.save(src, pnginfo=info)
    assert export(src, dst)["removed"] == 2
    with Image.open(dst) as clean:
        assert image.tobytes() == clean.tobytes()


@pytest.mark.parametrize("defect", ["bad-crc", "trailing", "cut", "bad-profile", "unknown"])
def test_invalid_print_never_appears(tmp_path, defect):
    src = tmp_path / "print.png"
    dst = tmp_path / "new.png"
    Image.new("RGB", (13, 8), "orange").save(src)
    data = src.read_bytes()
    if defect == "bad-crc":
        _insert(src, _chunk(b"tEXt", b"never")[:-4] + b"0000")
    elif defect == "trailing":
        src.write_bytes(data + b"more")
    elif defect == "cut":
        src.write_bytes(data[:31])
    else:
        _insert(src, _chunk(b"iCCP" if defect == "bad-profile" else b"eRRs", b"?"))
    with pytest.raises(ValueError):
        export(src, dst)
    assert not dst.exists() and list(tmp_path.iterdir()) == [src]
