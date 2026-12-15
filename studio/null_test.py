"""Sum a checked sound package and compare it with its master or a stereo editor export."""

import argparse
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from zipfile import ZipFile, BadZipFile

import numpy as np
import soundfile as sf

from . import archive, package_check
from .project import Episode, digest, need

UNIT = 2**-23


def _decode(source, ep, tag, subtype=None):
    with sf.SoundFile(source) as handle:
        need(
            handle.format in ("WAV", "WAVEX", "RF64")
            and (handle.samplerate, handle.channels, handle.frames) == (ep.sr, 2, ep.mix_samples),
            f"{tag} must be a stereo WAV at {ep.sr} Hz with {ep.mix_samples} frames",
        )
        need(subtype is None or handle.subtype == subtype, f"Expected {subtype} in {tag}")
        data = handle.read(dtype="float64")
    need(data.shape == (ep.mix_samples, 2) and np.isfinite(data).all(), f"Check samples in {tag}")
    return data


def _residual(a, b, sr):
    delta = np.abs(a - b)
    peak = float(np.max(delta))
    row, col = map(int, np.unravel_index(delta.argmax(), delta.shape))
    return dict(
        differing_channel_samples=int(np.count_nonzero(delta)),
        peak_24bit_steps=peak / UNIT,
        peak_dbfs=float(20 * np.log10(peak)) if peak else None,
        peak_position=dict(sample=row, seconds=row / sr, channel="LR"[col]) if peak else None,
    )


def compare(ep, package, *, bounce=None, compare_build=False):
    """Read files in place. Report external discrepancies separately from internal ones."""
    identity = digest(package)
    members = archive.inspect_archive(package)
    need(
        "master.json" in members and package_check.current(ep, package, members) == "sound",
        "Choose a current studio sound ZIP",
    )
    local = archive.stems(ep) if compare_build else None
    result = {
        "episode": ep.name,
        "archive_sha256": identity,
        "sample_rate": ep.sr,
        "frames": ep.mix_samples,
    }
    tracks = sorted(p for p in members if p.endswith(".wav") and p != "master.wav")
    matched = {}
    with ZipFile(package) as z:

        def load(key, fmt):
            blob = z.read(key)
            need(sha256(blob).hexdigest() == members[key], f"Package changed at {key}")
            data = _decode(BytesIO(blob), ep, key, fmt)
            if local is not None:
                expected = digest(local[key])
                other = _decode(local[key], ep, key, fmt)
                need(digest(local[key]) == expected, f"Local mix changed at {key}")
                matched[key] = dict(
                    package_sha256=members[key],
                    local_sha256=expected,
                    **_residual(other, data, ep.sr),
                )
            return data

        master = load("master.wav", "PCM_24")
        total = np.zeros_like(master)
        for key in tracks:
            track = load(key, "FLOAT")
            need(np.max(np.abs(track)) <= 1, f"Out-of-range float stem {key}")
            total += track
    result["stems"] = tracks
    result["sum_minus_master"] = _residual(total, master, ep.sr)
    # One master step for integer conversion plus at most 1/4 step per
    # correctly rounded float32 stem inside [-1, 1].
    limit = 1 + len(tracks) / 4
    result["rounding_bound_24bit_steps"] = limit
    result["within_rounding_bound"] = result["sum_minus_master"]["peak_24bit_steps"] <= limit
    if local is not None:
        current = archive.stems(ep)
        need(
            all(digest(current[k]) == m["local_sha256"] for k, m in matched.items()), "Local mix changed"
        )
        result["rebuild"] = matched
        result["byte_match"] = all(m["package_sha256"] == m["local_sha256"] for m in matched.values())
    if bounce is not None:
        check = digest(bounce)
        out = _decode(bounce, ep, "Export")
        need(digest(bounce) == check, "Export changed during the test")
        result["export_minus_master"] = dict(sha256=check, **_residual(out, master, ep.sr))
    need(digest(package) == identity, "Sound ZIP changed during the test")
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("package", type=Path)
    p.add_argument("--episode", default="habakkuk")
    p.add_argument("--variant")
    p.add_argument("--build-root", type=Path)
    p.add_argument("--bounce", type=Path, help="Compare a full-length WAV exported by the editor")
    p.add_argument(
        "--compare-build", action="store_true", help="Compare the checked local mix, track by track"
    )
    p.add_argument("--exact", action="store_true", help="Also require byte-identical local WAV files")
    args = p.parse_args()
    try:
        ep = Episode(args.episode, args.variant, args.build_root)
        result = compare(
            ep, args.package, bounce=args.bounce, compare_build=args.compare_build or args.exact
        )
        print(json.dumps(result, indent=2, allow_nan=False))
        return int(not result["within_rounding_bound"] or (args.exact and not result["byte_match"]))
    except (OSError, ValueError, RuntimeError, BadZipFile) as exc:
        print(f"Pika · {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
