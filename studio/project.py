"""One checked editorial clock, from a sourced line to a decoded frame."""

from contextlib import contextmanager
from uuid import uuid4
from dataclasses import dataclass, field, replace
import math
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
NAME = re.compile(r"[a-z][a-z0-9_]*\Z")


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


@contextmanager
def atomic_output(path):
    """Write to a new handle beside the destination. Publish only after close."""
    path = Path(path)
    path.parent.mkdir(exist_ok=True, parents=True)
    tmp = path.with_name(f".{uuid4().hex}.tmp")
    stream = tmp.open("x+b")
    try:
        with stream:
            yield stream
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def write(path, data):
    with atomic_output(path) as stream:
        stream.write((json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode("utf-8"))


def digest(path):
    with open(path, "rb") as src:
        return hashlib.file_digest(src, "sha256").hexdigest()


def fingerprint(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def need(condition, message):
    if not condition:
        raise ValueError(message)


SHOT_KINDS = {"illustration", "proposal", "reconstruction", "archive"}


def check_transcript_policy(ep):
    parent = getattr(ep, "parent", None)
    if parent and parent.data.get("transcript", {}).get("required"):
        profile = ep.data.get("transcript")
        need(
            isinstance(profile, dict) and profile.get("required") is True,
            "Keep transcript.required true for this source episode",
        )


def label_schedule(ep):
    """Collect consecutive shots into a single held context cue."""
    cues = []
    source = ep.data.get("editorial_labels", [])
    need(isinstance(source, list), "Editorial labels must be a list")
    for segment in source:
        need(
            isinstance(segment, dict) and set(segment) == {"first", "stop", "text"},
            "Use first/stop/text for an editorial label",
        )
        a, b = (
            ep.data.get("events", {}).get(anchor, anchor)
            for anchor in (segment["first"], segment["stop"])
        )
        txt = segment["text"]
        need(
            isinstance(txt, str) and txt.strip() == txt and txt and len(txt.splitlines()) == 1,
            "Keep a short label on one line",
        )
        need(
            type(a) is int and type(b) is int and 0 <= a < b <= ep.total and b - a >= ep.fps,
            "Label needs a full second on the clock",
        )
        need(not cues or a >= cues[-1][1], "Order the labels and leave only one on screen")
        cues.append((a, b, txt))
    # Optional editorial policy for a film mixing images of different status.
    # Keep a single disclosure through adjoining views. A rule requires the
    # cue to *start* on the transition, allowing an early fade before artwork.
    rules = ep.data.get("context_rules", {})
    need(isinstance(rules, dict) and rules.keys() <= SHOT_KINDS, "Unknown kind in context rules")
    need(
        all(isinstance(text, str) and text.strip() == text and text for text in rules.values()),
        "Use nonempty text for each context rule",
    )
    need(len(set(rules.values())) == len(rules), "Give each image status its own label")
    if getattr(ep, "parent", None):
        original = ep.parent.data.get("context_rules", {})
        for kind in sorted({s.kind for s in ep.shots} & original.keys()):
            need(rules.get(kind) == original[kind], f"Preserve the source context rule for {kind}")
    if rules:
        by_start = {a: txt for a, _, txt in cues}
        previous = None
        for shot in ep.shots:
            title = rules.get(shot.kind)
            if title and shot.kind != previous:
                need(by_start.get(shot.start) == title, f"Open {shot.id} with {title!r}")
            for a, b, text in cues:
                if text in rules.values() and max(shot.start, a) < min(shot.end, b):
                    need(text == title, f"Wrong label {text!r} over {shot.id}")
            previous = shot.kind
    return cues


def executable(name):
    cmd = os.environ.get(name.upper(), name)
    abspath = shutil.which(cmd)
    if not abspath:
        raise FileNotFoundError(f"Cannot find {cmd}. Set {name.upper()} or add {name} to PATH.")
    return abspath


def ff(*args, **kwargs):
    return subprocess.run(
        [executable("ffmpeg"), "-nostdin", "-hide_banner", "-loglevel", "error", "-y", *map(str, args)],
        check=True,
        **kwargs,
    )


@dataclass(frozen=True)
class Shot:
    id: str
    module: str
    start: int
    end: int
    purpose: str
    kind: str
    inputs: list
    samples: int = 48
    locators: dict = field(default_factory=dict)
    sync: list = field(default_factory=list)

    @property
    def count(self):
        return self.end - self.start

    def frames(self, mode):
        if mode == "all":
            return range(1, self.count + 1)
        if mode == "bookends":
            return sorted({1, (self.count + 1) // 2, self.count})
        result = sorted({int(n) for n in mode.split(",")})
        need(result and 1 <= min(result) <= max(result) <= self.count, f"Bad local frame for {self.id}")
        return result


class Episode:
    """Load the brief without importing any episode-specific code."""

    def __init__(self, name, variant=None, build_root=None):
        base, separator, edit = name.partition("@")
        need(NAME.fullmatch(base), "Episode name must be a slug")
        self.name = name
        self.variant = variant
        self.parent = None
        self._takes = {}
        self.pickups = []
        if separator:
            need(NAME.fullmatch(edit) and variant is None, "Use episode@edit without --variant")
            self.parent = Episode(base, build_root=build_root)
            self.home = self.parent.home / "edits" / edit
            self.build_root = self.parent.build_root / "edits" / edit
            need(
                self.home.resolve() == self.home
                and (self.home / "voice").resolve().is_relative_to(self.home),
                "Use a dedicated edit directory and voice folder",
            )
            self.output(self.build_root)
            self.sources = self.parent.sources
            self.data = read(self.home / "episode.json")
            self._load_edit()
            self.validate()
            return
        self.home = ROOT / "episodes" / name
        self.data = read(self.home / "episode.json")
        self.sources = read(self.claims_path)
        self.build_root = Path(build_root or ROOT / "build").resolve() / name
        self.width, self.height = self.data["size"]
        self.fps = self.data["fps"]
        self.total = self.data["frames"]
        self.sr = self.data["audio_rate"]
        cuts = self.data["shots"]
        if variant:
            need(variant in self.data.get("variants", {}), f"Unknown edit {variant}")
            override = self.data["variants"][variant]
            need(set(override).issubset({s["id"] for s in cuts}), "Unknown base cut in variant")
            cuts = [dict(cut, **override.get(cut["id"], {})) for cut in cuts]
        self.shots = [Shot(**entry) for entry in cuts]
        self.validate()

    def _load_edit(self):
        """Keep authored data intact. Build a new clock without changing any source shot."""
        parent = self.parent
        self.width, self.height = parent.width, parent.height
        self.fps, self.sr = parent.fps, parent.sr
        required = {"title", "shots", "narration", "mix"}
        optional = {
            "events",
            "parent_stems",
            "level_rides",
            "transcript",
            "caption_guards",
            "measurements",
            "editorial_labels",
            "context_rules",
            "label_clearance",
        }
        need(isinstance(self.data, dict) and required <= self.data.keys(), "Incomplete edit")
        extra = self.data.keys() - required - optional
        need(not extra, f"Unsupported edit fields {sorted(extra)}")
        names = self.data.get("parent_stems", [])
        need(
            isinstance(self.data["mix"], dict)
            and isinstance(names, list)
            and all(isinstance(k, str) and k in self.data["mix"] for k in names)
            and len(set(names)) == len(names),
            "List each reused parent stem once in parent_stems and set its mix levels",
        )
        cuts = self.data["shots"]
        need(isinstance(cuts, list) and cuts, "Provide a nonempty edit list")
        by_id = {shot.id: shot for shot in parent.shots + parent.pickups}
        self.shots = []
        self.total = 0
        for row in cuts:
            need(isinstance(row, dict) and row.keys() == {"id", "in", "out"}, "Use id, in and out")
            key, first, stop = row["id"], row["in"], row["out"]
            need(isinstance(key, str) and key in by_id, f"Unknown source shot {key}")
            need(key not in self._takes, f"Duplicate source shot {key}")
            take = by_id[key]
            need(
                type(first) is int and type(stop) is int and 0 <= first < stop <= take.count,
                f"Invalid source range for {key}",
            )
            self._takes[key] = (take, first)
            start = self.total
            self.total += stop - first
            self.shots.append(replace(take, start=start, end=self.total, sync=[]))

    @property
    def claims_path(self):
        return (self.parent or self).home / "source/claims.json"

    def take(self, shot):
        """Return the original shot and its zero-based trim offset."""
        return self._takes[shot.id] if self.parent else (shot, 0)

    def local(self, shot, frame):
        """Translate an output frame to a one-based render frame."""
        return frame - shot.start + self.take(shot)[1] + 1

    def require_source(self):
        need(self.parent is None, "Run artist commands on the source episode")

    def output(self, path):
        """Protect source builds from explicit output names and directory aliases."""
        path = Path(path)
        if self.parent:
            need(
                not self.build_root.is_relative_to((ROOT / "episodes").resolve())
                and self.build_root.resolve() == self.build_root
                and Path(os.path.abspath(path)).is_relative_to(self.build_root)
                and path.resolve().is_relative_to(self.build_root)
                and not (path.is_file() and path.stat().st_nlink > 1),
                "Keep alternate outputs inside this edit's build directory",
            )
        return path

    @property
    def seconds(self):
        return self.total / self.fps

    @property
    def milliseconds(self):
        return round(self.total * 1000 / self.fps)

    @property
    def mix_samples(self):
        return self.total * self.sr // self.fps

    @property
    def lines(self):
        return self.data["narration"]

    def _load_pickups(self):
        """A pickup has a local clock. It joins a timeline only when an edit selects it."""
        data = self.data.get("pickups", [])
        need(isinstance(data, list), "List pickup shots on the source episode")
        ids = {s["id"] for s in self.data["shots"]}
        for variant in self.data.get("variants", {}).values():
            ids.update(v["id"] for v in variant.values() if "id" in v)
        shots = []
        required = {"id", "module", "frames", "purpose", "kind", "inputs"}
        for row in data:
            need(
                isinstance(row, dict) and required <= row.keys() <= required | {"samples", "locators"},
                "Use id, module, frames, purpose, kind and inputs for each pickup",
            )
            need(
                type(row["frames"]) is int and row["frames"] > 0,
                "Use a positive pickup frame count",
            )
            need(
                isinstance(row["id"], str)
                and isinstance(row["module"], str)
                and row["id"] not in ids
                and row["id"] != "all",
                "Use a separate pickup ID",
            )
            need(
                isinstance(row["inputs"], list) and all(isinstance(x, str) and x for x in row["inputs"]),
                "List relative paths for pickup inputs",
            )
            need(
                isinstance(row["kind"], str)
                and isinstance(row["purpose"], str)
                and row["purpose"].strip(),
                "Supply a pickup purpose and picture kind",
            )
            ids.add(row["id"])
            item = dict(row)
            shots.append(Shot(start=0, end=item.pop("frames"), **item))
        return shots

    def validate(self):
        for val in (self.width, self.height, self.fps, self.total, self.sr):
            need(type(val) is int and val > 0, "Clock and dimensions must be positive integers")
        need(not self.width % 2 and not self.height % 2, "YUV 4:2:0 needs even dimensions")
        need(self.sr % self.fps == 0, "Choose a sample rate divisible by frame rate")
        events = self.data.get("events", {})
        need(isinstance(events, dict), "Expected an event name to frame map")
        for key, n in events.items():
            need(
                isinstance(key, str) and NAME.fullmatch(key) and type(n) is int and 0 <= n < self.total,
                f"Out-of-range event or invalid name {key}",
            )
        source_home = (self.parent or self).home
        pos, seen = 0, set()
        self.pickups = self._load_pickups() if not self.parent else []
        for i, shot in enumerate(self.shots + self.pickups):
            pickup = i >= len(self.shots)
            need(NAME.fullmatch(shot.id) and NAME.fullmatch(shot.module), f"Unsafe shot {shot.id}")
            need(shot.id not in seen, f"Duplicate shot {shot.id}")
            seen.add(shot.id)
            need(
                type(shot.start) is int
                and type(shot.end) is int
                and shot.start == (0 if pickup else pos)
                and shot.count > 0,
                f"Gap, overlap or non-integer frame at {shot.id}",
            )
            need(
                shot.purpose and shot.kind in SHOT_KINDS,
                f"Missing visual status at {shot.id}",
            )
            need(type(shot.samples) is int and shot.samples > 0, "Invalid sample budget")
            need(isinstance(shot.locators, dict), "Shot locators must be a dictionary")
            for mark in shot.sync:
                index = events.get(mark)
                need(
                    NAME.fullmatch(mark) and type(index) is int and shot.start <= index < shot.end,
                    f"Event {mark} outside {shot.id}",
                )
            for name, point in shot.locators.items():
                need(
                    NAME.fullmatch(name)
                    and isinstance(point, list)
                    and len(point) == 3
                    and all(type(x) in {int, float} and math.isfinite(x) for x in point),
                    f"Bad world-space locator {name} in {shot.id}",
                )
            for rel in shot.inputs:
                need(
                    source_home in (source_home / rel).resolve().parents and not Path(rel).is_absolute(),
                    f"Unsafe input {rel}",
                )
            if not pickup:
                pos = shot.end
        need(pos == self.total, "Cut list does not cover the full episode")
        used = set()
        for line in self.lines:
            key = line["id"]
            need(
                NAME.fullmatch(key) and key not in used and line["text"].strip(),
                "Missing or repeated line",
            )
            need(bool(line["claims"]), f"No reported basis for {key}")
            used.add(key)
            for claim in line["claims"]:
                note = self.sources["claims"].get(claim, {})
                need(note.get("basis") and note.get("sources"), f"Missing claim {claim}")
                for ref in note["sources"]:
                    item = self.sources["references"].get(ref, {})
                    need(
                        item.get("url", "").startswith("https://") and item.get("locator"),
                        f"Source needs URL and locator {ref}",
                    )
        need(used, "Provide a script")
        check_transcript_policy(self)
        labels = label_schedule(self)
        clearance = self.data.get("label_clearance", {})
        need(isinstance(clearance, dict), "Use a label clearance map")
        active = {s.id: s for s in self.shots + self.pickups}
        known = set(active) | {s["id"] for s in self.data["shots"]}
        for variant in self.data.get("variants", {}).values():
            known.update(s["id"] for s in variant.values() if "id" in s)
        for shot_id, points in clearance.items():
            need(
                shot_id in known and isinstance(points, dict) and points,
                "Check the clearance shot and points",
            )
            for point, pad in points.items():
                need(
                    (shot_id not in active or point in active[shot_id].locators)
                    and type(pad) in (int, float)
                    and 0 < pad < 0.5,
                    f"Check clearance for {shot_id}.{point} as a fraction of image width",
                )

        if self.parent:
            for key, points in self.parent.data.get("label_clearance", {}).items():
                shot = active.get(key)
                if shot and any(a < shot.end and b > shot.start for a, b, _ in labels):
                    for point, pad in points.items():
                        need(
                            clearance.get(key, {}).get(point, 0) >= pad,
                            f"Preserve source label clearance for {key}.{point}",
                        )

    def select(self, selected="all", *, include_pickups=True):
        """Named requests can include pickups. Timeline commands opt out. All means the cut."""
        if selected == "all":
            return self.shots
        names = selected.split(",")
        lookup = {s.id: s for s in self.shots}
        if include_pickups:
            lookup.update({s.id: s for s in self.pickups})
        need(set(names) <= set(lookup), f"Choose from {', '.join(lookup)}")
        return [lookup[n] for n in names]

    def path(self, *parts):
        return self.output(self.build_root.joinpath(*parts))

    def size(self, percent):
        w, h = (v * percent // 100 for v in (self.width, self.height))
        need(
            0 < percent <= 200 and w % 2 == 0 and h % 2 == 0 and w > 0 and h > 0,
            "Choose a positive scale up to 200% with even dimensions",
        )
        return w, h
