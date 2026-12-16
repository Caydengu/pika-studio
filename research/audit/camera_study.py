"""Paired sensitivity experiment using only the numerical BAL observations and lens estimates."""

import argparse
import bz2
from collections import Counter
import hashlib
import json
from pathlib import Path

import cv2
import numpy as np

from studio import photo_match
from studio.project import digest, need

DATA = {
    "trafalgar": ("21-11315", "4a4ed35e334af9a60661bf83f1e86842e772f22a967113932456c5ebcf40e5e6"),
    "dubrovnik": ("16-22106", "0d695947deb3fc3026e5434a904151b18fe8e60c0176e430dcb5e7a3da039ca5"),
    "venice": ("52-64053", "f378c9774e92f02b6b97f1e790458ebefb444ea26def60580a7e38224c43a753"),
}


def read(path, sha):
    data = path.read_bytes()
    need(hashlib.sha256(data).hexdigest() == sha, "Unexpected BAL file SHA-256")
    values = np.fromstring(bz2.decompress(data), sep=" ")
    n, p, q = map(int, values[:3])
    need(len(values) == 3 + q * 4 + n * 9 + p * 3, "BAL shape mismatch")
    obs = values[3 : 3 + q * 4].reshape(q, 4)
    cameras = values[3 + q * 4 : 3 + q * 4 + n * 9].reshape(n, 9)
    return values[-p * 3 :].reshape(p, 3), obs, cameras


def original_pose_errors(world, observations, pose):
    """Diagnostic on the published starting pose. The PnP solver never receives this pose."""
    focal, k1, k2 = pose[6:]
    p = world[observations[:, 0].astype(int)] @ cv2.Rodrigues(pose[:3])[0].T + pose[3:6]
    ideal = -p[:, :2] / p[:, 2:]
    r2 = (ideal**2).sum(axis=1, keepdims=True)
    predicted = focal * ideal * (1 + k1 * r2 + k2 * r2**2)
    observed = observations[:, 1:]
    radius = np.linalg.norm(observed, axis=1)
    r2 = (radius / focal) ** 2
    shift = np.abs(radius * (k1 * r2 + k2 * r2**2))
    return np.linalg.norm(predicted - observed, axis=1), shift


def split(pixels, camera, repeat):
    """Select 16 checks before examining point locations. Use no held point to rank fit candidates."""
    need(len(pixels) >= 40, "Need 24 fit candidates and 16 checks")
    order = np.random.default_rng([160, camera, repeat]).permutation(len(pixels))
    check, pool = order[:16], order[16:]
    xy = pixels[pool]
    central = np.argsort(np.sum((xy - xy.mean(axis=0)) ** 2, axis=1), kind="stable")
    chosen = [central[0]]
    distance = np.full(len(xy), np.inf)
    while len(chosen) < 24:
        distance = np.minimum(distance, np.sum((xy - xy[chosen[-1]]) ** 2, axis=1))
        distance[chosen] = -np.inf
        chosen.append(int(distance.argmax()))
    return dict(
        random6=pool[:6],
        random12=pool[:12],
        random24=pool[:24],
        centre12=pool[central[:12]],
        spread12=pool[chosen[:12]],
        spread24=pool[chosen],
        lens105=pool[chosen[:12]],
    ), check


def trial(world, observations, lens, camera, repeat, sha):
    """Preserve the published pixel metric. Use a virtual gate because image dimensions are absent."""
    xy = observations[:, 1:] * [1, -1]
    focal, k1, k2 = map(float, lens)
    half = np.ceil(np.abs(xy).max(axis=0)).astype(int) + 64
    size = (2 * half).tolist()
    choices, check = split(xy, camera, repeat)
    answer = {}
    for arm, indices in choices.items():
        controls = []
        for use, selection in [("fit", indices), ("check", check)]:
            for i in selection:
                pt = int(observations[i, 0])
                controls.append(
                    dict(
                        id=str(pt),
                        use=use,
                        visible=True,
                        world_m=world[pt].tolist(),
                        observed_px=(half + xy[i]).tolist(),
                        tolerance_px=5,
                    )
                )
        fixture = dict(
            schema="pika-photo-match-v1",
            reference=dict(
                kind="synthetic", label=f"BAL numeric gate, camera {camera}", sha256=sha, size_px=size
            ),
            world_basis="BAL numerical reconstruction coordinates, arbitrary scale, no surveyed metres",
            calibration=dict(
                basis="BAL input intrinsics in a virtual gate",
                model="opencv5",
                focal_px=focal * (1.05 if arm == "lens105" else 1),
                principal_px=half.tolist(),
                distortion=[k1, k2, 0, 0, 0],
                sensor_width_mm=36,
            ),
            crop_xywh_px=[0, 0, *size],
            size_px=size,
            controls=controls,
        )
        try:
            result = photo_match.solve(fixture)
        except (ValueError, RuntimeError, np.linalg.LinAlgError, cv2.error) as e:
            answer[arm] = {"error": "OpenCV solver" if isinstance(e, cv2.error) else str(e)}
            continue
        answer[arm] = dict(
            passed=result["status"] == "pass",
            clean_fit=result["fit"]["max_px"] <= 5,
            any_check_miss=result["check"]["max_px"] > 5,
            missed=result["fit"]["max_px"] <= 5 < result["check"]["max_px"],
            median=float(np.median([p["error_px"] for p in result["residuals"] if p["use"] == "check"])),
            rms=result["check"]["rms_px"],
        )
    return answer


def summarize(rows):
    done = [v for v in rows if "error" not in v]

    def med(key):
        return round(float(np.median([v[key] for v in done])), 4) if done else None

    return {
        "attempted": len(rows),
        "completed": len(done),
        "pass": sum(r["passed"] for r in done),
        "clean_fit": sum(r["clean_fit"] for r in done),
        "any_check_miss": sum(r["any_check_miss"] for r in done),
        "missed": sum(r["missed"] for r in done),
        "median_error": med("median"),
        "median_rms": med("rms"),
        "errors": dict(Counter(r["error"] for r in rows if "error" in r)),
    }


def unambiguous(world, obs):
    """Post-hoc robustness check. Drop every ambiguous 3D or pixel observation before sampling."""
    valid = np.ones(len(obs), bool)
    for part in (world[obs[:, 0].astype(int)].astype(np.float32), obs[:, 1:]):
        _, labels, counts = np.unique(part, axis=0, return_inverse=True, return_counts=True)
        valid &= counts[labels.ravel()] == 1
    return obs[valid]


def compare(rows, a, b, repeats):
    need(len(rows) % repeats == 0, "Keep cameras together")
    usable = []
    cameras = []
    for start in range(0, len(rows), repeats):
        pairs = [
            (r[a]["rms"], r[b]["rms"])
            for r in rows[start : start + repeats]
            if all("error" not in r[k] for k in (a, b))
        ]
        usable.extend(pairs)
        if len(pairs) > repeats // 2:
            cameras.append(float(np.median([x - y for x, y in pairs])))
    return dict(
        pairs=len(usable),
        lower=sum(j < k for j, k in usable),
        equal=sum(j == k for j, k in usable),
        excluded=len(rows) - len(usable),
        cameras=len(cameras),
        lower_cameras=sum(x < 0 for x in cameras),
    )


def paired_quartiles(rows, a, b):
    values = [r[a]["rms"] - r[b]["rms"] for r in rows if "error" not in r[a] and "error" not in r[b]]
    return [round(float(v), 4) for v in np.percentile(values, [25, 50, 75])] if values else None


def analyze(rows):
    pairs = {}
    for a, b in [
        ("random12", "random6"),
        ("random24", "random12"),
        ("spread12", "centre12"),
        ("spread12", "random12"),
        ("spread24", "random24"),
        ("spread24", "spread12"),
        ("spread12", "lens105"),
    ]:
        pairs[a + " vs " + b] = compare(rows, a, b, 5) | {
            "quartiles_difference_px": paired_quartiles(rows, a, b)
        }
    return dict(arms={key: summarize([r[key] for r in rows]) for key in rows[0]}, paired_rms=pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    result = dict(
        numpy=np.__version__,
        opencv=cv2.__version__,
        solver=digest(photo_match.__file__),
        protocol=digest(__file__),
        repeat=5,
        checks=16,
        sets={},
    )
    total, secondary = [], []
    baseline, distortion, fl = [], [], []
    for place, (key, sha) in DATA.items():
        name = f"problem-{key}-pre.txt.bz2"
        world, obs, poses = read(args.directory / name, sha)
        rows, clean = [], []
        dropped = 0
        for camera, pose in enumerate(poses):
            lens = pose[6:]
            picks = obs[obs[:, 0] == camera, 1:]
            errors, shift = original_pose_errors(world, picks, pose)
            baseline.append(errors)
            distortion.append(float(shift.max()))
            fl.append(float(lens[0]))
            filtered = unambiguous(world, picks)
            dropped += len(picks) - len(filtered)
            for i in range(result["repeat"]):
                rows.append(trial(world, picks, lens, camera, i, sha))
                clean.append(trial(world, filtered, lens, camera, i, sha))
        result["sets"][place] = dict(
            source=f"https://grail.cs.washington.edu/projects/bal/data/{place}/{name}",
            sha256=sha,
            cameras=len(poses),
            observations=len(obs),
            points=len(world),
            without_duplicates=dict(dropped=dropped, **analyze(clean)),
            **analyze(rows),
        )
        total.extend(rows)
        secondary.extend(clean)
    original = np.concatenate(baseline)
    result["starting_poses"] = dict(
        over5=int((original > 5).sum()),
        count=len(original),
        median_error_px=round(float(np.median(original)), 5),
        max_radial_change_at_observed_radius_px=round(max(distortion), 9),
        focal_range_px=[round(min(fl), 2), round(max(fl), 2)],
    )
    result["all"] = analyze(total)
    result["without_duplicates"] = analyze(secondary)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
