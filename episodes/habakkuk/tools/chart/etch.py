"""Illustrative engraved paper. Narrow swells cut by an imaginary burin."""

import argparse
from hashlib import sha256
from pathlib import Path

import cv2
import numpy as np

DEFAULT = Path(__file__).resolve().parents[2] / "scenes" / "chart_art"


def generate(out):
    out.mkdir(parents=True, exist_ok=True)
    path = out / "engraving.png"
    if path.is_symlink():
        raise ValueError(f"Refusing to replace symlink {path.name}")
    cv2.setNumThreads(2)
    rng = np.random.default_rng(157)
    N = 3072
    a = np.zeros((N, N), np.uint8)
    L = 44

    def noise(step, anis=1):
        return cv2.resize(
            rng.standard_normal(
                (max(round(N / step), 2), max(round(N / step / anis), 2)), dtype=np.float32
            ),
            (N, N),
            interpolation=cv2.INTER_CUBIC,
        )

    xx = np.arange(N, dtype=float)
    for r in range(-3, N // L + 4):
        y0 = L * r
        # Slightly uneven, interrupted parallel strokes grouped into longer swells.
        wave = (
            8 * np.sin(xx * 0.023 + 0.1 * r)
            + 7 * np.sin(xx * 0.037 - 0.25 * r)
            + 6 * np.sin(xx * 0.051 + 0.509 * r)
            + 24 * np.sin(xx * 0.007 - 0.324 * r)
        )
        y = y0 + wave
        i = int(rng.integers(-200, 44))
        while i < N:
            c = max(0, i)
            n = int(rng.uniform(44, 289))
            x = xx[c : i + n]
            yy = y[c : i + n]
            if len(x) < 5:
                break
            strength = rng.uniform(0.48, 1.0)
            w = rng.uniform(1.7, 4.2)
            for k in range(rng.choice([1, 2, 3], p=[0.53, 0.34, 0.13])):
                t = np.linspace(0, 1, len(x))
                thick = 0.26 + w * (1.0 - k * 0.26) * np.sin(t * np.pi) ** 0.5
                offset = yy + 9 * k + np.sin(t * np.pi) * k * 1.5
                top = np.stack([x, offset - thick / 2], axis=-1)
                bot = np.stack([x[::-1], (offset + thick / 2)[::-1]], axis=-1)
                cv2.fillPoly(
                    a,
                    [np.rint(np.concatenate([top, bot]) * 4).astype(np.int32)],
                    int(241 * strength * (1 - 0.19 * k)),
                    cv2.LINE_AA,
                    shift=2,
                )
            i += n + int(rng.integers(14, 129))
    paper = np.clip(0.72 + noise(2) * 0.17 + noise(6, 4) * 0.12 + noise(70) * 0.17, 0.16, 1.0)
    a = (a * paper).astype(np.uint8)
    r = (xx - N / 2) / (N * 0.5)
    distance = (r[:, None] ** 2 + r**2) ** 0.5
    fade = np.sin(np.clip((1 - distance) / 0.65, 0, 1) * np.pi / 2) ** 2
    a = (a * fade).astype(np.uint8)

    ok, buffer = cv2.imencode(".png", a)
    if not ok:
        raise ValueError("Could not encode engraving.png")
    path.write_bytes(buffer.tobytes())
    print(sha256(buffer).hexdigest(), path.name, sep="  ")


def main():
    parser = argparse.ArgumentParser(
        description="Generate the radial wave engraving for the opening macro view."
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
    except (OSError, ValueError, cv2.error) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
