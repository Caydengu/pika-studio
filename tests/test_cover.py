"""The art desk bundles just approved picture bytes and the selected cover copy."""

from base64 import b64decode
from binascii import crc32
import json
from struct import pack

import cv2
import numpy as np
import pytest

from studio import cover
from studio.project import read, write, digest


def image(tmp_path, w=270, h=480):
    art = tmp_path / "private-printer-name.png"
    colors = np.random.default_rng(73).integers(0, 65535, (h, w, 3), np.uint16)
    assert cv2.imwrite(str(art), colors)
    details, dropped = cover._scan(art)
    assert not dropped
    write(
        art.with_suffix(".json"),
        dict(
            schema="pika-print-v1",
            view=dict(size=[w, h]),
            print=dict(**details, sha256=digest(art), file=art.name),
        ),
    )
    return art


def embedded(html, tag):
    return html.split(f'id="{tag}"', 1)[1].split(">", 1)[1].split("</script>", 1)[0]


def test_self_contained_print_and_original_type(tmp_path):
    src = image(tmp_path)
    html = tmp_path / "desk.html"
    report = cover.export(html, still=src)
    assert report["print"]["sha256"] == digest(src) and report["sha256"] == digest(html)
    text = html.read_text()
    assert b64decode(embedded(text, "stock")) == src.read_bytes()
    assert json.loads(embedded(text, "settings-data")) == dict(
        layout=read(cover.DEFAULT), image=report["print"]
    )
    assert src.name not in text and str(tmp_path) not in text
    assert "connect-src 'none'" in text and "localStorage" not in text
    assert text.count("SIL OPEN FONT LICENSE Version 1.1") >= 2
    with pytest.raises(ValueError, match="new HTML"):
        cover.export(html, still=src)


def test_layout_is_plain_text_and_cannot_introduce_a_second_image(tmp_path):
    settings = read(cover.DEFAULT) | dict(headline=["</script><b>", "@@MEDIA@@"])
    layout = tmp_path / "layout.json"
    write(layout, settings)
    html = tmp_path / "blank.html"
    cover.export(html, layout=layout)
    text = html.read_text()
    assert "</script><b>" not in text
    assert json.loads(embedded(text, "settings-data"))["layout"] == settings
    assert embedded(text, "stock") == ""


@pytest.mark.parametrize(
    "bad",
    [
        dict(schema=1),
        dict(unknown=42),
        dict(context=""),
        dict(context="A" * 33),
        dict(context="A\nword"),
        dict(headline="A"),
        dict(headline=["A", ""]),
        dict(headline=["1", "2", "3"]),
        dict(font="Unknown"),
        dict(top=290),
        dict(top=True),
        dict(scale=119),
        dict(scale=220),
    ],
)
def test_reject_invalid_copy(bad):
    with pytest.raises(ValueError):
        cover.validate(read(cover.DEFAULT) | bad)


def test_reject_metadata_even_on_fresh_receipt(tmp_path):
    art = image(tmp_path)
    data = art.read_bytes()
    pos = data.index(b"IDAT") - 4
    txt = b"Camera\x00/private/notes"
    art.write_bytes(
        data[:pos] + pack(">I", len(txt)) + b"tEXt" + txt + pack(">I", crc32(b"tEXt" + txt)) + data[pos:]
    )
    rec = art.with_suffix(".json")
    report = read(rec)
    report["print"]["sha256"] = digest(art)
    write(rec, report)
    with pytest.raises(ValueError, match="metadata"):
        cover.export(tmp_path / "unsafe.html", still=art)


def test_mismatched_print_size_or_digest(tmp_path):
    with pytest.raises(ValueError, match="9:16"):
        cover.print_info(image(tmp_path, 480, 270))
    art = image(tmp_path)
    rec = art.with_suffix(".json")
    data = read(rec)
    data["print"]["sha256"] = "f" * 64
    write(rec, data)
    with pytest.raises(ValueError, match="differs"):
        cover.print_info(art)


def test_copy_changed_before_link(tmp_path, monkeypatch):
    src = image(tmp_path)
    dest = tmp_path / "stale.html"
    original = cover.page
    local = tmp_path / "layout.json"
    write(local, read(cover.DEFAULT))

    def changed(*args):
        payload = original(*args)
        write(local, read(local) | dict(top=500))
        return payload

    monkeypatch.setattr(cover, "page", changed)
    with pytest.raises(ValueError, match="changed"):
        cover.export(dest, layout=local, still=src)
    assert not dest.exists()
