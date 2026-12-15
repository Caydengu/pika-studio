"""Project parent cues into a named edit for review without retiming anything."""

import argparse
import json
from pathlib import Path

from .project import Episode, need


def project_events(ep):
    """Compare by cue name. A reused name alone cannot restore a trimmed source frame."""
    need(ep.parent, "Select an alternate with --episode episode@edit")
    cuts = {s.id: s for s in ep.shots}
    authored = ep.data.get("events", {})
    rows = {}
    cues = ep.parent.data.get("events", {})
    for name, frame in sorted(cues.items(), key=lambda pair: (pair[1], pair[0])):
        source = next(s for s in ep.parent.shots if s.start <= frame < s.end)
        cut = cuts.get(source.id)
        actual = authored.get(name)
        projected = None
        reason = "shot_omitted"
        if cut:
            offset = frame - source.start - ep.take(cut)[1]
            reason = "trimmed"
            if 0 <= offset < cut.count:
                projected = cut.start + offset
                reason = "cue_omitted" if actual is None else None
        delta = actual - projected if reason is None else None
        rows[name] = dict(
            shot=source.id,
            source_frame=frame,
            projected_frame=projected,
            authored_frame=actual,
            delta=delta,
            status="omitted" if reason else "shifted" if delta else "same",
            reason=reason,
        )
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--episode", required=True)
    parser.add_argument("--build-root", type=Path)
    args = parser.parse_args(argv)
    try:
        ep = Episode(args.episode, build_root=args.build_root)
        rows = project_events(ep)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    new = {name: f for name, f in sorted(ep.data.get("events", {}).items()) if name not in rows}
    print(
        json.dumps(
            dict(episode=ep.name, source_episode=ep.parent.name, events=rows, new_events=new), indent=2
        )
    )


if __name__ == "__main__":
    main()
