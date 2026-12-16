"""Compare 54 independent landmark fits to the released virtual camera poses."""

import argparse
import json
import math
from pathlib import Path

from studio.photo_match import solve
from studio.project import digest, need, read, write


def benchmark(path, reports=None):
    controls = read(Path(__file__).with_name("synthetic.json"))
    need(digest(path) == controls["reference"]["sha256"], "Check SHA-256 of the original waterline.json")
    frames = read(path)["frames"]
    results = []
    centres, axes = [], []
    for frame in frames:
        n = frame["frame"]
        controls["reference"]["label"] = f"Waterline, sample {n} from waterline.json"
        for point, xy in zip(controls["controls"], frame["targets_px"], strict=True):
            point["observed_px"] = xy
        # Fit without supplying any saved position, orientation or neighbouring pose.
        report = solve(controls, reference=path)
        need(report["status"] == "pass", f"Check sample {n}")
        results.append(report)
        camera = report["camera"]
        centres.append(math.dist(camera["position"], frame["position"]))
        for row in range(3):
            for col in range(3):
                axes.append(abs(camera["world"][row][col] - frame["world"][row][col]))
    if reports is not None:
        reports.mkdir()
        for i, report in enumerate(results, 1):
            write(reports / f"camera-{i:02d}.json", report)
    return dict(
        poses=len(results),
        checks=sum(r["check"]["count"] for r in results),
        max_position_error_m=max(centres),
        max_axis_element_error=max(axes),
        max_fit_error_px=max(r["fit"]["max_px"] for r in results),
        max_check_error_px=max(r["check"]["max_px"] for r in results),
        source_sha256=controls["reference"]["sha256"],
        solver=results[0]["solver"],
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("record", type=Path)
    p.add_argument("--reports", type=Path, help="New directory for the 54 numerical reports")
    args = p.parse_args()
    try:
        print(json.dumps(benchmark(args.record, args.reports), indent=2))
    except (OSError, ValueError) as exc:
        p.error(str(exc))
