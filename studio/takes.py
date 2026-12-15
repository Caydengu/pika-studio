"""List or render the source frames used by an edit, including optional pickups."""

import argparse
from dataclasses import dataclass

from . import renderer
from .capacity import estimate
from .project import Episode, Shot, fingerprint, need, read


@dataclass(frozen=True)
class Take:
    shot: Shot
    first: int
    last: int
    frames: tuple[int, ...]
    recipe_hash: str


def plan(ep, shots="all", *, scale=100, samples=None, bookends=False):
    """Keep the original scene duration even when the first retained frame is in the middle."""
    selected = ep.select(shots, include_pickups=False)
    need(
        selected and len({s.id for s in selected}) == len(selected), "Choose distinct shots in this edit"
    )
    need(
        type(scale) is int and (samples is None or (type(samples) is int and samples > 0)),
        "Check scale and samples",
    )
    takes = []
    for cut in selected:
        source, offset = ep.take(cut)
        first = offset + 1
        last = offset + cut.count
        frames = tuple(offset + i for i in cut.frames("bookends" if bookends else "all"))
        spec = renderer.recipe(ep, cut, scale, samples)
        takes.append(Take(source, first, last, frames, fingerprint(spec)))
    return tuple(takes)


def _same(ep):
    source = ep.parent or ep
    need(
        read(ep.home / "episode.json") == ep.data
        and read(source.home / "episode.json") == source.data
        and read(ep.claims_path) == ep.sources,
        "Edit or claims changed during rendering. Plan the revision again.",
    )


def execute(ep, shots="all", *, scale=100, samples=None, bookends=False, device="auto", blend=False):
    """Delegate to the source episode. Never copy plates into a separate edit or replace approvals."""
    source = ep.parent or ep
    options = dict(scale=scale, samples=samples, bookends=bookends)
    takes = plan(ep, shots, **options)
    # Check the whole selection before the first write, even for a three-frame rehearsal.
    survey = estimate(ep, shots, scale=scale, samples=samples, check=True)
    need(
        not survey["totals"]["mismatched"],
        "Indexed source bytes changed. Review the affected frames first.",
    )
    for item in takes:
        _same(ep)
        need(
            fingerprint(renderer.recipe(source, item.shot, scale, samples)) == item.recipe_hash,
            f"Source changed during rendering. Recheck {item.shot.id}.",
        )
        frames = ",".join(map(str, item.frames))
        renderer.render(
            source, item.shot, percent=scale, samples=samples, frames=frames, blend=blend, device=device
        )
    _same(ep)
    need(plan(ep, shots, **options) == takes, "Source selection changed during rendering")
    return takes


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode", required=True)
    p.add_argument("--variant")
    p.add_argument("--scale", type=int, default=100)
    p.add_argument("--samples", type=int)
    p.add_argument("--shots", default="all")
    p.add_argument(
        "--bookends", action="store_true", help="First, middle and final retained frame of each shot"
    )
    p.add_argument(
        "--render", action="store_true", help="Fill missing frames in the shared source cache"
    )
    p.add_argument("--blend", action="store_true", help="Also request packed source scenes")
    p.add_argument(
        "--device", choices=["auto", "cpu", "optix", "cuda", "hip", "metal", "oneapi"], default="auto"
    )
    args = p.parse_args(argv)
    try:
        need(args.render or not args.blend, "Select --render to request packed scenes")
        ep = Episode(args.episode, variant=args.variant)
        options = dict(scale=args.scale, samples=args.samples, bookends=args.bookends)
        takes = plan(ep, args.shots, **options)
        print(f"{ep.name} · {len(takes)} takes · {sum(len(t.frames) for t in takes)} requested frames")
        for item in takes:
            scope = ",".join(map(str, item.frames)) if args.bookends else f"{item.first}–{item.last}"
            print(
                f"{item.shot.id:15} Blender {scope:16} of {item.shot.count:4}   {item.recipe_hash[:16]}"
            )
        if args.render:
            execute(ep, args.shots, **options, device=args.device, blend=args.blend)
            print("Finished the selected frames. Use studio.capacity --check to review the full edit.")
        else:
            print("Plan only. Use --render to start Blender if needed.")
    except (ValueError, OSError, RuntimeError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
