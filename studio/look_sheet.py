"""Prepare unlabelled three-way colour comparisons and a private answer key."""

import argparse
from io import BytesIO
from PIL import Image
from os.path import abspath
from hashlib import sha256
from pathlib import Path
import random
import tempfile

import cv2
import numpy as np

from .compare_renders import Take
from .look import for_timeline, process, PARAMETERS
from .project import Episode, digest, need, write


def treatments(base):
    """Pilot tests. An episode with no finish gets a true pass-through in slot zero."""
    k = base or {key: spec[1] for key, spec in PARAMETERS.items()}
    soft = dict(
        strength=0.20,
        balance=0.09,
        falloff=k["falloff"] * 0.40,
        lift=k["lift"] * 0.17,
        crisp=min(0.052, k["crisp"] * 0.55),
        grain=0.91,
        chroma=max(0.90, k["chroma"] * 0.95),
        bloom=0.15,
    )
    dense = dict(
        strength=1.37,
        balance=max(-1.45, min(1.45, k["balance"] * 1.25)),
        falloff=min(0.19, k["falloff"] * 1.46),
        lift=min(9.55, k["lift"] + 4.20),
        crisp=min(0.165, k["crisp"] * 1.47),
        grain=1.93,
        chroma=min(1.0, k["chroma"] * 0.912),
        bloom=min(0.73, k["bloom"] * 1.38),
    )
    return [base, soft, dense]


def arrange(seed, i, same, pair):
    if i == same:
        return [0, 0, 0]
    if i == pair:
        return [2, 0, 2]
    return random.Random(seed * 80 + i - 1).sample(range(3), 3)


def point(ep, address):
    fields = address.split(":")
    need(
        len(fields) in {2, 4} and fields[0] in {s.id for s in ep.shots},
        "Use shot:frame or shot:frame:x:y",
    )
    shot = ep.select(fields[0])[0]
    n = int(fields[1])
    need(1 <= n <= shot.count, f"Check local frame of {shot.id}")
    xy = tuple(map(float, fields[2:])) if len(fields) == 4 else (0.5, 0.5)
    need(all(0 <= v <= 1 for v in xy), "Use a fractional centre between 0 and 1")
    return shot, n, xy


def card(frame, index, settings, order, xy):
    """Phone preview above a one-to-one detail after supersampling."""
    h, w, _ = frame.shape
    width = min(324, w)
    preview_h = round(h * width / w)
    detail_h = min(186, h)
    centre = tuple(
        max(c / 2 - 0.5, min(v * d, d - c / 2 - 0.5)) for v, d, c in zip(xy, (w, h), (width, detail_h))
    )
    footer = np.full((7, width, 3), 24, np.uint8)
    spacer = np.full((preview_h + 7 + detail_h, 6, 3), 24, np.uint8)
    cols = {}
    for j in set(order):
        pix = process(frame, index, settings[j])
        small = cv2.resize(pix, (width, preview_h), interpolation=cv2.INTER_AREA)
        x, y = (
            min(d - c, max(0, round(v - (c - 1) / 2)))
            for v, d, c in zip(centre, (w, h), (width, detail_h))
        )
        cols[j] = np.vstack([small, footer, pix[y : y + detail_h, x : x + width]])
    return np.hstack([np.hstack([cols[j], spacer]) for j in order])


def run(ep, addresses, out, *, scale=200, samples=None, seed=103, same=None, pair=None):
    ep.require_source()
    input_path = Path(out)
    out = Path(abspath(out))
    need(
        input_path.resolve() == out
        and out.resolve() == out
        and not out.exists()
        and not out.is_symlink()
        and not out.is_relative_to(ep.path("frames")),
        "Choose an unused output folder outside the render cache",
    )
    need(len(addresses) > 0, "Choose frames")
    controls = [n for n in (same, pair) if n is not None]
    need(
        len(controls) == len(set(controls))
        and all(type(n) is int and 1 <= n <= len(addresses) for n in controls),
        "Use distinct one-based control positions on the list",
    )
    todo = [point(ep, x) for x in addresses]
    looks = for_timeline(ep)
    key = dict(
        schema="pika-look-v1",
        episode=ep.name,
        variant=ep.variant,
        seed=seed,
        scale=scale,
        samples=samples,
        legend=["episode", "softer", "denser"],
        cards=[],
    )
    out.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        stage = Path(tmp) / "grades"
        (stage / "cards").mkdir(parents=True)
        for i, (shot, n, xy) in enumerate(todo, 1):
            view = Take(ep, shot, scale, samples)
            view.get(n, (9, 16))
            row = view.receipt()["frames"][0]
            data = (view.stage / f"{n:04d}.png").read_bytes()
            need(sha256(data).hexdigest() == row["png"], "Plate changed during review")
            with Image.open(BytesIO(data)) as source:
                frame = cv2.cvtColor(np.asarray(source.convert("RGB")), cv2.COLOR_RGB2BGR)
            if scale > 100:
                frame = cv2.resize(frame, ep.size(100), interpolation=cv2.INTER_AREA)
            sets = treatments(looks[shot.id])
            order = arrange(seed, i, same, pair)
            index = shot.start + n - 1
            target = stage / "cards" / f"{i:02d}.png"
            need(cv2.imwrite(str(target), card(frame, index, sets, order, xy)), "Cannot save card")
            key["cards"].append(
                dict(
                    name=target.name,
                    shot=shot.id,
                    frame=index,
                    detail=xy,
                    order=order,
                    settings=sets,
                    recipe=view.uid,
                    source=row,
                    sha256=digest(target),
                )
            )
        write(stage / "key.json", key)
        need(not out.exists(), "Output became occupied")
        stage.rename(out)
    return out / "cards"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode", required=True)
    p.add_argument("--variant")
    p.add_argument("--build-root", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--scale", type=int, default=200)
    p.add_argument("--samples", type=int)
    p.add_argument("--seed", type=int, default=103)
    p.add_argument("--same", type=int, help="Position of a card with three identical treatments")
    p.add_argument("--pair", type=int, help="Position of a card with matching outer treatments")
    p.add_argument("frames", nargs="+", help="shot:frame or shot:frame:x:y with fractional centre")
    args = p.parse_args(argv)
    try:
        ep = Episode(args.episode, args.variant, args.build_root)
        print(
            run(
                ep,
                args.frames,
                args.out,
                scale=args.scale,
                samples=args.samples,
                seed=args.seed,
                same=args.same,
                pair=args.pair,
            )
        )
    except (ValueError, OSError, cv2.error) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
