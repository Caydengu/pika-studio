"""Compare two independent renders of every frame before accepting a high-resolution take."""

import argparse
import base64
from hashlib import sha256
from html import escape
from io import BytesIO
import math
from pathlib import Path
import tempfile

import numpy as np
from PIL import Image

from . import capacity, frame_manifest, renderer
from .project import Episode, atomic_output, digest, fingerprint, need, read, write


class Take:
    """One camera and its current image recipe. Legacy unindexed frames are identified."""

    def __init__(self, ep, shot, scale, samples):
        need(samples is None or type(samples) is int and samples > 0, "Choose a positive sample budget")
        self.ep = ep
        self.shot = shot
        self.opt = (scale, samples)
        self.spec = renderer.recipe(ep, shot, scale, samples)
        self.uid = fingerprint(self.spec)
        self.stage = ep.path("frames", shot.id, self.uid[:16])
        self.size = tuple(self.spec["size"])
        self.rows = []
        self.validate()
        self.index = frame_manifest.load(self.stage, self.uid)
        self.times, self.bad = capacity._read_times(self.stage / "timing.jsonl", shot.count)

    def validate(self):
        place = self.stage / "recipe.json"
        need(place.resolve() == place and read(place) == self.spec, f"Review {self.shot.id} recipe")

    def get(self, n, grid):
        path = self.stage / f"{n:04d}.png"
        side = path.with_suffix(".projection.json")
        need(not path.is_symlink() and not side.is_symlink(), "Use original frames")
        data = path.read_bytes()
        identity = sha256(data).hexdigest()
        points = renderer.projection(path, self.shot, n)
        need(points is not None, f"Bad projection at {n}")
        projection = digest(side) if self.shot.locators else None
        row = self.index.get(str(n), [identity, projection, "unindexed"])
        need(
            isinstance(row, list)
            and len(row) == 3
            and row[:2] == [identity, projection]
            and (str(n) not in self.index or row[2] in ("rendered", "approved")),
            f"Changed indexed image or projection at {n}",
        )
        if n in self.times:
            need(self.times[n][1] == len(data), f"Byte count changed at {n}")
        with Image.open(BytesIO(data)) as im:
            need(
                im.format == "PNG" and im.size == self.size and not im.is_animated,
                f"Expected a single PNG of size {self.size} at {n}",
            )
            sample = np.asarray(im.convert("RGB").resize(grid, Image.Resampling.BOX), dtype=np.float32)
        self.rows.append(
            dict(local=n, png=identity, projection=projection, index=row[2], timed=n in self.times)
        )
        return sample, points

    def receipt(self):
        self.validate()
        need(
            self.spec == renderer.recipe(self.ep, self.shot, *self.opt)
            and self.index == frame_manifest.load(self.stage, self.uid)
            and (self.times, self.bad)
            == capacity._read_times(self.stage / "timing.jsonl", self.shot.count),
            "Inputs changed. Stop writers and compare again",
        )
        return dict(
            recipe=self.uid,
            size=self.size,
            samples=self.spec["samples"],
            bad_log_rows=self.bad,
            frames=self.rows,
        )


def inspect_pair(previous, here, following, size):
    """Compare frame n with rehearsal n and its immediate neighbours only."""
    n, (final, loc), (proof, ref) = here

    def distance(other):
        return float(np.mean(np.abs(final - other)))

    same = distance(proof)
    shifts = {0: same}
    for delta, adjacent in ((-1, previous), (1, following)):
        if adjacent is not None:
            shifts[delta] = distance(adjacent[2][0])
    best = min(shifts, key=shifts.get)
    lead = same - shifts[best]
    offset = max(
        (math.hypot((p[0] - ref[k][0]) * size[0], (p[1] - ref[k][1]) * size[1]) for k, p in loc.items()),
        default=0,
    )
    repeat = previous is not None and np.array_equal(previous[1][0], final)
    return dict(
        local=n,
        mae=round(same, 6),
        neighbour=best if lead > 0.25 else 0,
        advantage=round(lead, 6),
        repeat=repeat,
        projection_px=round(offset, 6),
    )


def compare(ep, shot, scale=200, samples=None, proof_scale=50, proof_samples=24):
    source, skip = ep.take(shot)
    owner = ep.parent or ep
    a = Take(owner, source, scale, samples)
    b = Take(owner, source, proof_scale, proof_samples)
    need(a.uid != b.uid, "Use independently rendered takes")
    grid = (90, max(1, round(90 * ep.height / ep.width)))

    def pair(f):
        return f, a.get(f + skip, grid), b.get(f + skip, grid)

    previous = None
    current = pair(1)
    metrics = []
    for n in range(1, shot.count + 1):
        following = pair(n + 1) if n < shot.count else None
        metric = inspect_pair(previous, current, following, a.size)
        metric.update(film=shot.start + n - 1, blender=n + skip)
        metrics.append(metric)
        previous, current = current, following
    worst = max(metrics, key=lambda r: r["mae"])
    inspect = [r["local"] for r in metrics if r["neighbour"] or r["repeat"] or r["projection_px"] > 0.5]
    report = dict(
        shot=shot.id,
        frames=shot.count,
        first=shot.start,
        first_blender_frame=skip + 1,
        fps=ep.fps,
        grid=grid,
        final=a.receipt(),
        proof=b.receipt(),
        mean=round(sum(r["mae"] for r in metrics) / len(metrics), 6),
        peak=worst["mae"],
        worst=worst["local"],
        inspect=inspect,
        metrics=metrics,
    )
    return report


def comparison_still(ep, shot, take, n):
    frame = take["frames"][n - 1]["local"]
    path = (ep.parent or ep).path("frames", shot, take["recipe"][:16], f"{frame:04d}.png")
    need(path.resolve() == path, "Use original frames")
    data = path.read_bytes()
    need(sha256(data).hexdigest() == take["frames"][n - 1]["png"], "Picture changed during review")
    with Image.open(BytesIO(data)) as im:
        card = im.convert("RGB")
        card.thumbnail((504, 896), Image.Resampling.LANCZOS)
        buf = BytesIO()
        card.save(buf, "JPEG", quality=91, subsampling=0, optimize=True)
    return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def page(ep, report):
    """One contact strip per shot. Displayed images are downsampled from the checked files."""
    title = escape(ep.data["title"])

    def label(name):
        return escape(name.replace("_", " ").capitalize())

    body = [
        f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{title} · Camera comparison</title>
<style>
*{{box-sizing:border-box}}html{{background:#101817;color:#edf2ed;font:17px/1.45 system-ui}}
body{{max-width:1110px;margin:0 auto;padding:clamp(16px,4vw,48px)}}
h1,h2,p{{max-width:44rem;margin:.45rem 0}}.over{{color:#dbb678;letter-spacing:.14em;font-weight:650;font-size:.84rem}}
h1{{font:400 clamp(2rem,5vw,3.4rem)/1.07 Georgia,serif;letter-spacing:-.025em}}h2{{font-size:1.5rem}}
section{{border-top:1px solid #576662;margin-top:2.25rem;padding-top:1.3rem}}
nav{{display:flex;margin-top:1.4rem;gap:.4rem 1rem;flex-wrap:wrap}}
a{{color:#edcc8e;text-underline-offset:4px}}strong{{font-weight:600;color:#ffda99}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,265px),1fr));gap:1.4rem 1rem;margin-top:1.3rem}}
figure{{margin:0}}.pair,.key{{display:grid;grid-template-columns:1fr 1fr;gap:3px}}
img{{display:block;width:100%;height:auto}}figcaption{{font-weight:550}}
p,.key{{color:#b4c4bf}}.key{{font-size:.86rem;margin-top:.3rem}}
code,.nums{{font-variant-numeric:tabular-nums}}nav a:focus-visible{{outline:2px solid #fff}}
</style><body>
<header id="top"><div class="over">PIKA STUDIO &nbsp; / &nbsp; RENDER REVIEW</div><h1>{title}</h1>
<p>The rehearsal is on the left. The finishing pass is on the right.
Check the same instant at the start, the largest measured difference and the end of each shot.
A change in fine detail is expected. Check camera travel, the timing of action and the position of the horizon.</p>
<p>Measurements use small ungraded RGB images. The stills here are larger, compressed previews.
Film positions begin at zero. Blender numbers refer to the original camera, including any trimmed lead. Passages are compared only within the visible range. The sample budget is in samples per pixel (spp).</p></header>"""
    ]
    body.append(
        "<nav aria-label='Shots'>"
        + "".join(f'<a href="#s{i}">{label(r["shot"])}</a>' for i, r in enumerate(report["shots"]))
        + "</nav>"
    )
    for i, r in enumerate(report["shots"]):

        def note(k):
            return " × ".join(map(str, r[k]["size"])) + " · " + str(r[k]["samples"]) + " spp"

        count = r["frames"]
        body.append(
            f'<section id="s{i}"><div class="over">SHOT {next(j for j, shot in enumerate(ep.shots, 1) if shot.id == r["shot"]):02}</div><h2>{label(r["shot"])}</h2>'
            f"<p>{escape(ep.select(r['shot'])[0].purpose)}</p>"
            f'<p class="nums">{count} frames at {r["fps"]} fps<br>{note("proof")} &nbsp;→&nbsp; {note("final")}</p>'
            f"<p>Mean absolute difference {r['mean']:.2f} on a 0–255 scale. Peak {r['peak']:.2f} at film frame {r['first'] + r['worst'] - 1}.</p>"
        )
        if r["inspect"]:
            body.append(
                "<strong>Review motion or projected marks at "
                + ", ".join(map(str, r["inspect"]))
                + ".</strong>"
            )
        body.append("<div class='grid'>")
        for n in sorted({1, r["worst"], count, *r["inspect"][:3]}):
            metric = r["metrics"][n - 1]
            hit = " · peak" if n == r["worst"] else ""
            body.append(
                f'<figure><figcaption>Film {metric["film"]} · Blender {metric["blender"]}{hit}</figcaption><div class="pair">'
            )
            for tag in ("proof", "final"):
                url = comparison_still(ep, r["shot"], r[tag], n)
                body.append(
                    f'<img loading="lazy" src="{url}" alt="{escape(r["shot"])} {tag}, frame {n}">'
                )
            body.append('</div><div class="key"><span>Rehearsal</span><span>Finish</span></div>')
            if metric["repeat"]:
                body.append("<strong>Repeated preview</strong>")
            if metric["neighbour"]:
                body.append(
                    f"<strong>Closest to Blender rehearsal {metric['blender'] + metric['neighbour']}</strong>"
                )
            if metric["projection_px"] > 0.5:
                body.append(f"<strong>Mark displaced {metric['projection_px']:.2f} px</strong>")
            body.append("</figure>")
        body.append("</div><p><a href='#top'>Back to shots</a></p></section>")
    body.append(
        "<p>Inspect the full-size animation for fine texture, sound and visual plausibility. The report approves no frames.</p></body></html>"
    )
    return "\n".join(body)


def run(ep, shots, dest, **options):
    dest = ep.output(Path(dest).absolute())
    need(
        dest == dest.resolve()
        and not dest.exists()
        and not dest.is_relative_to((ep.parent or ep).path("frames"))
        and not dest.is_relative_to(ep.path("frames")),
        "Choose an unused review folder outside the render cache",
    )
    names = ep.select(shots)
    need(len({s.id for s in names}) == len(names), "List each shot once")
    report = dict(schema="pika-takes-v1", episode=ep.name, variant=ep.variant, shots=[])
    if ep.parent:
        report.update(
            source=ep.parent.name,
            edit_sha256=digest(ep.home / "episode.json"),
            source_sha256=digest(ep.parent.home / "episode.json"),
        )
    for s in names:
        row = compare(ep, s, **options)
        print(
            s.id,
            "·",
            s.count,
            "frames · peak",
            row["peak"],
            "at film",
            row["first"] + row["worst"] - 1,
            "· Blender",
            row["first_blender_frame"] + row["worst"] - 1,
            "· check film frames",
            [row["first"] + f - 1 for f in row["inspect"]],
            flush=True,
        )
        report["shots"].append(row)
    dest.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "comparison"
        write(stage / "comparison.json", report)
        with atomic_output(stage / "index.html") as stream:
            stream.write(page(ep, report).encode())
        if ep.parent:
            for owner, key in ((ep, "edit_sha256"), (ep.parent, "source_sha256")):
                path = owner.home / "episode.json"
                need(
                    read(path) == owner.data and digest(path) == report[key],
                    "Episode changed during review",
                )
        need(not dest.exists(), "The output directory is now occupied")
        stage.rename(dest)
    return dest / "index.html"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--variant")
    parser.add_argument("--shots", default="all")
    parser.add_argument("--build-root", type=Path)
    parser.add_argument("--scale", type=int, default=200)
    parser.add_argument("--samples", type=int)
    parser.add_argument("--proof-scale", type=int, default=50)
    parser.add_argument("--proof-samples", type=int, default=24)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    try:
        ep = Episode(args.episode, args.variant, args.build_root)
        print(
            run(
                ep,
                args.shots,
                args.out,
                scale=args.scale,
                samples=args.samples,
                proof_scale=args.proof_scale,
                proof_samples=args.proof_samples,
            )
        )
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
