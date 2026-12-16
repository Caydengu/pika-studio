"""Show the camera clock for each named film edition."""

from .project import Episode, need


def editions(source, also=()):
    """Use the original shot clock even when an edit omits the head of the take."""
    source.require_source()
    result = [source]
    for name in also:
        e = Episode(name)
        need(
            e.parent and e.parent.name == source.name and not source.variant and e.fps == source.fps,
            "Use an edit of this source episode",
        )
        need(all(e.name != other.name for other in result), "Duplicate edit")
        result.append(e)
    return result


def rows(episode, selected=None):
    """All four endpoints are included. Film numbering starts at 0 and Blender at 1."""
    return [
        dict(
            shot=s.id,
            first=s.start,
            last=s.end - 1,
            take_in=episode.local(s, s.start),
            take_out=episode.local(s, s.end - 1),
        )
        for s in episode.shots
        if selected is None or s.id in selected
    ]


def table(source, also, selected):
    if not also:
        return "For a different cut, look up the shot in the edit ZIP’s `Timeline.json`. Its film start and end follow that edit’s clock. The end is excluded. The two Blender frame numbers are inclusive."
    edits = editions(source, also)
    lines = [
        "## Find a frame in an edit",
        "",
        "Film frames start at zero. The Blender scene for each shot starts at one. Both ends of every range below are included. In the video editor, frame one displays film frame zero.",
        "",
        "| Edition | Seconds | Shot | Film frames | Blender scene frames |",
        "| --- | ---: | --- | ---: | ---: |",
    ]
    for ep in edits:
        for shot in rows(ep, selected):
            lines.append(
                f"| `{ep.name}` | {ep.seconds:.2f} | `{shot['shot']}` | {shot['first']}–{shot['last']} | {shot['take_in']}–{shot['take_out']} |"
            )
    lines.extend(
        [
            "",
            "Only shots used in a cut appear in its rows. For a changed cut, follow the source ranges in its own `Timeline.json`.",
        ]
    )
    return "\n".join(lines)


def catalogue(source, also, prefix, previews=False):
    """Describe the sources without requiring a finished encode, motion cache or narration."""
    from .archive import scene_list
    from .collection import IDENTIFIER, _image
    from . import renderer, frame_manifest
    from .project import digest, fingerprint

    need(IDENTIFIER.fullmatch(prefix) and ".." not in prefix, "Choose a short filename prefix")
    cuts = editions(source, also)
    known = {
        shot.id: name + ".blend"
        for name, shot, _ in scene_list(source, True if source.pickups else False)
    }
    result = []
    for ep in cuts:
        shots = rows(ep)
        for row, edit_shot in zip(shots, ep.shots, strict=True):
            shot = ep.take(edit_shot)[0]
            key = shot.id
            name = "native" if key in known else key
            row.update(
                scene=known.get(key, f"{key}/{key}.blend"),
                package=prefix + "-" + name + ".zip",
                kind=shot.kind,
                purpose=shot.purpose,
            )
            if previews:
                mid = (row["take_in"] + row["take_out"]) // 2
                stage = renderer.folder(source, shot, 50, 24)
                recipe = renderer.recipe(source, shot, 50, 24)
                approvals = frame_manifest.load(stage, fingerprint(recipe))
                f = stage / f"{mid:04d}.png"
                need(
                    str(mid) in approvals and digest(f) == approvals[str(mid)][0],
                    f"Check the preview for {key} · {mid}",
                )
                row.update(image=_image(f, 420), still=mid)
                need(digest(f) == approvals[str(mid)][0], "Image changed during export")
        result.append(
            dict(
                name=ep.name,
                label=f"{ep.seconds:.2f} s",
                fps=ep.fps,
                frames=ep.total,
                title=ep.data["title"],
                shots=shots,
            )
        )
    return result


def export(source, also, prefix, output, previews=False):
    from base64 import b64encode
    from html import escape
    from pathlib import Path
    from .cover import FONT, OFL, SERIF, LICENCE
    from .project import atomic_output
    from .screening import _safe

    output = Path(output)
    need(
        not output.exists() and not output.is_symlink() and output.suffix == ".html",
        "Choose a new HTML file",
    )
    source.output(output)
    data = catalogue(source, also, prefix, previews)
    html = Path(__file__).with_suffix(".html").read_text(encoding="utf-8")
    for marker, value in {
        "@@SANS@@": b64encode(FONT.read_bytes()).decode("ascii"),
        "@@SERIF@@": b64encode(SERIF.read_bytes()).decode("ascii"),
        "@@OFL@@": escape(OFL.read_text(encoding="utf-8")),
        "@@OFS@@": escape(LICENCE.read_text(encoding="utf-8")),
        "@@DATA@@": _safe(data),
    }.items():
        need(html.count(marker) == 1, "Check frame guide template")
        html = html.replace(marker, value)
    with atomic_output(output) as handle:
        handle.write(html.encode("utf-8"))
    return output


def main():
    import argparse
    from pathlib import Path

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--episode", required=True)
    p.add_argument("--also", action="append", default=[])
    p.add_argument("--prefix", required=True)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument(
        "--previews",
        action="store_true",
        help="Include indexed pictures rendered at 50 percent with 24 samples",
    )
    args = p.parse_args()
    try:
        print(export(Episode(args.episode), args.also, args.prefix, args.out, args.previews))
    except (ValueError, KeyError, TypeError, OSError, IndexError) as exc:
        p.error(str(exc))


if __name__ == "__main__":
    main()
