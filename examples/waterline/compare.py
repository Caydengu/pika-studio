"""Show which import errors a moving camera's screen coordinates can reveal."""

from argparse import ArgumentParser
from copy import deepcopy
import json
from pathlib import Path

from studio import lens_match as lens
from studio.project import digest, need, read


def scaled(data, factor):
    duplicate = deepcopy(data)
    for point in duplicate["targets_m"]:
        point[:] = [v * factor for v in point]
    for r in duplicate["frames"]:
        r["focus_m"] *= factor
        for axis in range(3):
            r["position"][axis] *= factor
            r["world"][axis][3] *= factor
    return duplicate


def observations(data, *, omit_shift=False):
    rows = {}
    for r in data["frames"]:
        if omit_shift:
            r = dict(r, shift=[0, 0])
        points = lens.project(r, data["size_px"], data["gate_mm"][0], data["targets_m"])
        for i, xy in enumerate(points, start=1):
            rows[(r["frame"], i)] = tuple(xy)
    return rows


def report(folder):
    record = folder / "waterline.json"
    expected = folder / "expected.csv"
    source = read(record)
    rt = read(folder / "roundtrip.json")
    truth = lens.parse(expected)
    need(truth == lens.table(source), "The CSV and the JSON disagree")
    need(
        source["camera"] == "waterline" and len(source["frames"]) == 54,
        "Use the 54-frame waterline test",
    )
    projection = lens.verify(source, rt, folder / "waterline.fbx")
    large = scaled(source, 100)
    shifted = lens.compare(truth, observations(source, omit_shift=True))
    # Compare the overlapping 53 frames only. Use original Blender samples
    # in both tables to exclude the projection implementation from the slip.
    now = {k: v for k, v in truth.items() if k[0] < 54}
    later = {(n, i): truth[n + 1, i] for n, i in now}
    wrong_frame = lens.compare(now, later)
    result = {
        "source_sha256": digest(record),
        "source_fbx_sha256": rt["fbx_sha256"],
        "blender": rt["blender"],
        "fbx_reimport": rt["worst"],
        "n_frames": len(source["frames"]),
        "fps": source["fps"],
        "size_px": source["size_px"],
        "reference_metres": lens.distances(source),
        "project_in_numpy": projection,
        "zero_shift": shifted,
        "one_frame_late_except_last": wrong_frame,
        "hundred_times_larger": lens.compare(truth, observations(large)),
        "hundred_times_larger_metres": lens.distances(large),
    }
    if "preview" in rt:
        movie = folder / "reference.mp4"
        need(digest(movie) == rt["preview"]["sha256"], "The preview changed")
        result.update(reference_sha256=digest(movie), samples_per_pixel=rt["preview"]["samples"])
    return result


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("folder", type=Path)
    print(json.dumps(report(p.parse_args().folder), indent=2, allow_nan=False))
