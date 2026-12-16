"""Measure the display-referred change in each pair of published Cycles tests."""

import argparse
import base64
from tempfile import TemporaryDirectory
import json
from pathlib import Path

import cv2
import numpy as np

from .print_export import _scan
from .project import digest, read, need


def unpack(page, field):
    # Read the data blocks as text. No browser or script evaluation is required.
    name = '<script type="application/json" id="' + field + '">'
    need(page.count(name) == 1, "Missing or repeated data block")
    return json.loads(page[page.index(name) + len(name) : page.index("</script>", page.index(name))])


def rgb(images, name, record, size):
    encoded = images[name]
    prefix = "data:image/png;base64,"
    need(encoded.startswith(prefix), "Keep lossless PNGs")
    png = base64.b64decode(encoded[len(prefix) :], validate=True)
    with TemporaryDirectory(prefix="pika-print-") as temp:
        print_file = Path(temp) / "plate.png"
        print_file.write_bytes(png)
        meta, removed = _scan(print_file)
    need(meta["bits"] == 16 and list(meta["size"]) == size, "Check bit depth and image dimensions")
    need(
        not removed and meta["idat_sha256"] == record["portable_idat_sha256"],
        "Changed compressed pixels or metadata",
    )
    pic = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
    need(
        pic is not None and pic.shape == (size[1], size[0], 3) and pic.dtype == np.uint16,
        "Expected RGB16",
    )
    return pic


def change(left, right):
    # Absolute first, before averaging channels. Preserve the original precision.
    need(left.shape == right.shape and left.dtype == right.dtype == np.uint16, "Choose a matching pair")
    error = np.abs(left.astype(np.int32) - right.astype(np.int32)).mean(axis=-1) / 257
    return dict(mean=round(float(error.mean()), 5), p99=round(float(np.percentile(error, 99)), 5))


def measure(path):
    meta = path.with_suffix(".json")
    page = path.read_text(encoding="utf-8")
    info = read(meta)
    need(unpack(page, "manifest") == info, "The HTML and JSON differ")
    images = unpack(page, "images")
    rows = info["renders"]
    need(set(images) == set(rows), "Check the inventory")
    result = {}
    for name, row in rows.items():
        if row["test"] == "finished":
            continue
        view = row["view"]
        original = view + "-finished"
        size = info["views"][view]["size"]
        a = rgb(images, original, rows[original], size)
        b = rgb(images, name, row, size)
        result[name] = change(a, b)
    return dict(
        file=path.name,
        page_sha256=digest(path),
        report_sha256=digest(meta),
        source_sha256=info["source_sha256"],
        units="Absolute difference per pixel, averaged across RGB channels, expressed on a 0–255 scale. Mean and 99th percentile across the entire image. Each comparison includes any sampling and denoising differences.",
        results=result,
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("page", type=Path)
    args = p.parse_args()
    try:
        print(json.dumps(measure(args.page), indent=2, ensure_ascii=False))
    except (OSError, KeyError, TypeError, ValueError) as e:
        p.error(str(e))


if __name__ == "__main__":
    main()
