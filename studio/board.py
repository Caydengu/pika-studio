"""Make a read-only, offline storyboard of selected takes before a complete render."""

import argparse
from base64 import b64encode
from hashlib import sha256
from html import escape
from io import BytesIO
import os
from pathlib import Path
import re
import subprocess
from tempfile import TemporaryDirectory

from PIL import Image

from . import compare_renders, evidence, records, renderer, screening, sound
from .project import Episode, digest, executable, fingerprint, need

TEMPLATE = Path(__file__).with_suffix(".html")
BAD = (ValueError, OSError, KeyError, TypeError, IndexError, AttributeError, OverflowError)


def _sample(take, local):
    file = take.stage / f"{local:04d}.png"
    if not file.exists() and not file.is_symlink():
        return {"state": "missing"}
    try:
        w, h = take.size
        scale = min(1, 360 / w, 640 / h)
        size = max(1, round(w * scale)), max(1, round(h * scale))
        image, _ = take.get(local, size)
        receipt = take.rows[-1]
        if receipt["index"] == "unindexed":
            return {"state": "unindexed"}
        f = BytesIO()
        Image.fromarray(image.astype("uint8")).save(f, "JPEG", quality=91, subsampling=0)
        return dict(
            state=receipt["index"],
            png=receipt["png"],
            projection=receipt["projection"],
            preview=b64encode(f.getvalue()).decode("ascii"),
        )
    except BAD:
        return {"state": "check"}


def inspect(ep, shot, scale, samples):
    """An absent or changed sample keeps its position. Never substitute another frame."""
    origin, offset = ep.take(shot)
    base = ep.parent or ep
    spec = renderer.recipe(base, origin, scale, samples)
    uid = fingerprint(spec)
    stage = base.path("frames", origin.id, uid[:16])
    pair = [(f + offset, shot.start + f - 1) for f in shot.frames("bookends")]
    positions = [dict(local=local, frame=frame) for local, frame in pair]
    result = dict(size=spec["size"], samples=spec["samples"], recipe=uid, pictures=positions)
    if not stage.exists() and not stage.is_symlink():
        for p in positions:
            p["state"] = "missing"
        return result
    try:
        take = compare_renders.Take(base, origin, scale, samples)
        need(take.uid == uid, "Recipe changed before sampling")
        for p in positions:
            p.update(_sample(take, p["local"]))
        take.receipt()
    except BAD:
        result["pictures"] = [dict(local=local, frame=frame, state="check") for local, frame in pair]
    return result


def _mix(ep):
    source = sound.checked_master(ep)
    stamp = digest(source)
    with TemporaryDirectory() as work:
        path = Path(work) / "sound.mp3"
        subprocess.run(
            [
                executable("ffmpeg"),
                "-nostdin",
                "-v",
                "error",
                "-xerror",
                "-n",
                "-i",
                str(source),
                "-vn",
                "-map_metadata",
                "-1",
                "-codec:a",
                "libmp3lame",
                "-b:a",
                "160k",
                str(path),
            ],
            check=True,
        )
        blob = path.read_bytes()
    need(digest(sound.checked_master(ep)) == stamp and blob, "Mix changed during export")
    return dict(sha256=sha256(blob).hexdigest(), wav=stamp, mp3=b64encode(blob).decode("ascii"))


def snapshot(ep, *, scale=50, samples=None, compare=None, audio=False):
    selections = [(scale, samples)]
    if compare is not None:
        selections.append(compare)
    for pct, n in selections:
        need(type(pct) is int and (n is None or type(n) is int and n > 0), "Check scale and samples")
        ep.size(pct)
    records.audit(ep, distribute=True)
    index = evidence.build(ep)
    cards = []
    for shot in ep.shots:
        row = index["shots"][shot.id]
        words = [r for r in index["lines"].values() if shot.id in r["shots"]]
        picture = row.get("picture", {})
        claims = list(
            dict.fromkeys(pid for group in [picture, *words] for pid in group.get("claims", []))
        )
        refs = list(dict.fromkeys(key for pid in claims for key in index["claims"][pid]["sources"]))
        links = []
        for key in refs:
            ref = index["references"][key]
            links.append(
                dict(
                    label=ref.get("title") or key,
                    url=screening._link(ref["url"]),
                    locator=ref["locator"],
                )
            )
        takes = [inspect(ep, shot, *choice) for choice in selections]
        cards.append(
            dict(
                id=shot.id,
                purpose=shot.purpose,
                kind=shot.kind,
                start=shot.start,
                end=shot.end,
                lines=[r["text"] for r in words],
                note=picture.get("interpretation", ""),
                sources=links,
                credit=row.get("archive", {}).get("credit", ""),
                takes=takes,
            )
        )
    if compare is not None:
        need(
            any(t["takes"][0]["recipe"] != t["takes"][1]["recipe"] for t in cards),
            "Use distinct take settings",
        )
    track = _mix(ep) if audio else None
    need(index == evidence.build(ep), "Edit changed. Refresh the board.")
    return dict(
        schema="pika-board-v1",
        title=index["title"],
        episode=ep.name,
        fps=ep.fps,
        total=ep.total,
        inputs=index["inputs"],
        cards=cards,
        selections=selections,
        audio=track,
    )


def page(data):
    text = TEMPLATE.read_text(encoding="utf-8")
    values = {
        "@@DATA@@": screening._safe(data),
        "@@OFL@@": escape(screening.OFL.read_text(encoding="utf-8")),
        "@@FACE@@": b64encode(screening.FONT.read_bytes()).decode("ascii"),
        "@@TITLE@@": escape(data["title"]),
    }
    need(all(text.count(key) == 1 for key in values), "Check storyboard template")
    return re.sub("|".join(map(re.escape, values)), lambda match: values[match.group()], text)


def run(ep, out, **options):
    path = ep.output(Path(out).absolute())
    need(
        path.suffix.lower() == ".html"
        and path.resolve() == path
        and not path.exists()
        and not path.is_symlink(),
        "Use a new HTML file",
    )
    for item in (ep, ep.parent or ep):
        need(
            not path.is_relative_to(item.home) and not path.is_relative_to(item.path("frames")),
            "Keep the board outside source and frame directories",
        )
    data = snapshot(ep, **options)
    content = page(data).encode("utf-8")
    path.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=path.parent) as tmp:
        dest = Path(tmp) / "snapshot.html"
        dest.write_bytes(content)
        os.link(dest, path)
    return data


def main():
    cmd = argparse.ArgumentParser(description=__doc__)
    cmd.add_argument("--episode", required=True)
    cmd.add_argument("--variant")
    cmd.add_argument("--scale", type=int, default=50)
    cmd.add_argument(
        "--samples", type=int, help="Choose 24 for the pilot rehearsal. Default uses shot settings."
    )
    cmd.add_argument("--compare-scale", type=int)
    cmd.add_argument("--compare-samples", type=int)
    cmd.add_argument("--audio", action="store_true")
    cmd.add_argument("--out", required=True, type=Path)
    a = cmd.parse_args()
    try:
        need(a.compare_scale is not None or a.compare_samples is None, "Supply a comparison scale")
        pair = None if a.compare_scale is None else (a.compare_scale, a.compare_samples)
        data = run(
            Episode(a.episode, variant=a.variant),
            a.out,
            scale=a.scale,
            samples=a.samples,
            compare=pair,
            audio=a.audio,
        )
        for i, (pct, spp) in enumerate(data["selections"]):
            frames = [p for card in data["cards"] for p in card["takes"][i]["pictures"]]
            ok = sum(p["state"] in ("rendered", "approved") for p in frames)
            print(f"{pct}% · {spp or 'shot'} samples · {ok}/{len(frames)} sampled pictures matched")
        print(a.out)
    except (ValueError, OSError, KeyError, subprocess.SubprocessError) as exc:
        cmd.error(str(exc))


if __name__ == "__main__":
    main()
