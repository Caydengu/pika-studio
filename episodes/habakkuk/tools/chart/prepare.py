"""Illustrative open Atlantic • Public domain Natural Earth land geometry.

Output uses a spherical azimuthal equidistant projection. No administrative,
navigational or wartime data. Coordinates in the Blender scene are in 1000 km.
"""

import argparse
import json
from hashlib import sha256
from itertools import pairwise
from pathlib import Path
from struct import unpack_from
from zipfile import BadZipFile, ZipFile

import cv2
import numpy as np
import shapely as sh

DEFAULT = Path(__file__).resolve().parents[2] / "scenes" / "chart_art"
ARCHIVE = Path(__file__).resolve().parent / "source" / "ne_50m_land.zip"
EXPECTED_SHA256 = "0b8e670cf80dce9cbebe2a193bc44ba5602758c22e1fa603980553646d7ff162"
s = 320
W, H = s * 12, s * 17
bounds = (-6, -7, 6, 10)


def project(lon, lat):
    a = np.radians(np.asarray(lon) + 31)
    b = np.radians(lat)
    b0 = np.radians(52)
    x = np.cos(b) * np.sin(a)
    y = np.cos(b0) * np.sin(b) - np.sin(b0) * np.cos(b) * np.cos(a)
    z = np.sin(b0) * np.sin(b) + np.cos(b0) * np.cos(b) * np.cos(a)
    r = np.sqrt(x * x + y * y)
    k = np.arctan2(r, z) * 6.371 / np.maximum(1e-9, r)
    return np.stack([x * k, y * k], axis=-1)


def rings():
    # Natural Earth polygons can be split across records. Ignore interior lakes.
    with ZipFile(ARCHIVE) as archive:
        shp = archive.read("ne_50m_land.shp")
    i = 100
    while i < len(shp):
        n = unpack_from(">i", shp, i + 4)[0] * 2
        data = memoryview(shp)[i + 8 : i + 8 + n]
        i += n + 8
        if unpack_from("<i", data)[0] != 5:
            raise ValueError("Unexpected geometry in Natural Earth Land")
        parts, points = unpack_from("<ii", data, 36)
        starts = list(unpack_from("<" + str(parts) + "i", data, 44)) + [points]
        for a, b in pairwise(starts):
            xy = np.frombuffer(
                data, dtype="<f8", count=(b - a) * 2, offset=44 + 4 * parts + 16 * a
            ).reshape(-1, 2)
            if xy[:, 1].max() < -9:
                continue
            if sh.is_ccw(sh.LinearRing(xy)):
                continue
            # Clip the reverse hemisphere before projection to keep pole seams outside frame.
            poly = sh.clip_by_rect(sh.make_valid(sh.Polygon(xy)), -181, -15, 181, 91)
            for piece in sh.get_parts(poly):
                if piece.geom_type != "Polygon":
                    continue
                line = sh.segmentize(piece, 1.0).exterior.coords
                yield sh.make_valid(sh.Polygon(project(*np.asarray(line).T)))


def px(line):
    return np.rint((np.array(line) - [-6, 10]) * [s, -s]).astype("int32")


def coast(out):
    area = sh.box(*bounds)
    pieces = [sh.intersection(item, area) for item in rings() if sh.intersects(item, area)]
    q = sh.get_parts(sh.union_all(pieces))
    land = np.zeros((H, W), np.uint8)
    geometry = []
    for item in q:
        if item.geom_type != "Polygon" or item.area < 0.00001:
            continue
        for part in sh.get_parts(item.simplify(0.0018)):
            if part.geom_type != "Polygon":
                continue
            xy = np.asarray(part.exterior.coords)
            cv2.fillPoly(land, [px(xy)], 255, lineType=cv2.LINE_AA)
            geometry.append(xy[:-1].round(5).tolist())
    print("Land polygons", len(geometry), sum(map(len, geometry)))
    write(out / "coast.json", json.dumps(geometry, separators=(",", ":")).encode("ascii"))
    return land


def grid():
    grid = np.zeros((H, W), np.uint8)
    for lon in range(-180, 180, 10):
        cv2.polylines(grid, [px(project(lon, np.linspace(-15, 90, 801)))], False, 178, 1, cv2.LINE_AA)
    for lat in range(-10, 90, 10):
        cv2.polylines(grid, [px(project(np.linspace(-180, 180, 1801), lat))], False, 178, 1, cv2.LINE_AA)
    return grid


def smooth(t):
    t = np.clip(t, 0, 1)
    return t * t * (3.0 - 2.0 * t)


def stripe(t, width):
    return 1 - smooth(np.abs(t) - width + 0.5)


def write(path, payload):
    if path.is_symlink():
        raise ValueError(f"Refusing to replace symlink {path.name}")
    path.write_bytes(payload)
    print(sha256(payload).hexdigest(), path.name, sep="  ")


def generate(out):
    if sha256(ARCHIVE.read_bytes()).hexdigest() != EXPECTED_SHA256:
        raise ValueError("Unexpected SHA-256 for source/ne_50m_land.zip")
    out.mkdir(parents=True, exist_ok=True)
    cv2.setNumThreads(2)
    land = coast(out)
    net = grid()
    water = cv2.distanceTransform(np.uint8(land < 128), cv2.DIST_L2, 5)
    inland = cv2.distanceTransform(np.uint8(land >= 128), cv2.DIST_L2, 5)
    rng = np.random.default_rng(1943)

    def noise(size, ratio=1):
        return cv2.resize(
            rng.standard_normal((round(H / size), round(W / size / ratio)), dtype=np.float32),
            (W, H),
            interpolation=cv2.INTER_CUBIC,
        )

    def texture(name, arr):
        ok, buffer = cv2.imencode(
            ".png", np.clip(arr, 0, 255).astype(np.uint8), [cv2.IMWRITE_PNG_COMPRESSION, 6]
        )
        if not ok:
            raise ValueError(f"Could not encode {name}.png")
        write(out / (name + ".png"), buffer.tobytes())

    # Graduated shore engraving. The curved strokes repeat the contours, not depth.
    fleck = noise(1)
    grit = 0.55 * noise(2.4) + 0.35 * noise(10) + 0.25 * noise(58) + 0.31 * noise(1.1, 6.2)
    wind = 0.51 * noise(2.7, 12) + 0.33 * noise(6, 5) + 0.23 * noise(27)
    ocean = 25 + 6 * grit + 6 * wind + 4 * fleck + 13 * noise(233) + 8 * noise(58)
    ocean += net * 0.52
    ocean += 57 * np.exp(-water / 17)
    for d, w in [(5, 1.55), (11, 1.0), (19, 1.0), (30, 0.9)]:
        ocean += stripe(water - d + 0.66 * grit, w) * (121 - d) * smooth(1.0 + 0.6 * wind + 0.18 * fleck)
    ocean += stripe(water, 1.45) * 100
    # An irregular web of faint folds on the engraved stock. No repeated motif.
    Y = 10 - np.arange(H, dtype=np.float32)[:, None] / s
    X = np.arange(W, dtype=np.float32)[None, :] / s - 6

    def fold(a, weight):
        a = a + grit * 0.6
        return (stripe(a, 1.4) * 43 + np.exp(-np.abs(a) * 0.08) * 30 * np.sign(a)) * weight

    wrinkles = (
        fold((X - 0.08 * Y - 0.38) * s, 0.45)
        + fold((Y + 0.047 * X + 0.635) * s, 0.42)
        + fold((Y + 0.047 * X - 1.15) * s, 0.28)
    )
    ocean += wrinkles
    ocean *= 0.85 + 0.16 * smooth(water / 5.0)
    texture("sea", ocean)
    lands = 178 + 26 * grit + 16 * fleck + 15 * noise(117) + 9 * noise(22)
    lands += wrinkles * 0.74 - net * 0.55
    lands -= 67 * np.exp(-inland / 20)
    lands += 78 * stripe(inland - 2.5, 0.98) - 55 * stripe(inland - 6.2, 0.78)
    lands += 28 * stripe(inland - 8.2, 0.85)
    texture("land", lands)
    texture("paper", 128 + wrinkles * 1.8 + 23 * grit + 12 * fleck + 11 * noise(4, 3.6))


def main():
    parser = argparse.ArgumentParser(
        description="Generate North Atlantic relief geometry, sea, land and paper masks."
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT,
        metavar="DIR",
        help="Output directory, defaulting to the episode's scenes/chart_art",
    )
    args = parser.parse_args()
    try:
        generate(args.output)
    except (OSError, ValueError, cv2.error, BadZipFile) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
