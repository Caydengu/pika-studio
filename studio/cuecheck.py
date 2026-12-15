"""Check guarded phrases against the active cut after clock and cue validation."""

import re
import unicodedata

from .project import need


def tokenize(text):
    text = unicodedata.normalize("NFC", text.casefold())
    text = re.sub(r"(?<=\w)['’](?=\w)|(?<=\d),(?=\d{3}\b)", "", text)
    return re.findall(r"\d+(?:\.\d+)+|[^\W_]+", text)


def check_guards(ep, cues):
    """Require each phrase exactly once and all its visible frames on allowed shots."""
    guards = ep.data.get("caption_guards", {})
    need(isinstance(guards, dict), "caption_guards must map phrases to shot IDs")
    if not guards:
        return

    known = {shot.id for shot in ep.shots}
    known.update(shot["id"] for shot in ep.data.get("shots", []))
    for variant in ep.data.get("variants", {}).values():
        known.update(change["id"] for change in variant.values() if "id" in change)

    words, owners = [], []
    for i, cue in enumerate(cues):
        tokens = tokenize(cue.text)
        words.extend(tokens)
        owners.extend([i] * len(tokens))

    leaks = []
    for phrase, allowed in guards.items():
        label = f"caption_guards[{phrase!r}]"
        key = tokenize(phrase)
        need(key, f"{label} needs at least one word")
        if isinstance(allowed, str):
            allowed = [allowed]
        need(isinstance(allowed, list) and allowed, f"{label} needs a shot ID or nonempty list")
        for name in allowed:
            need(isinstance(name, str) and name in known, f"{label} unknown shot {name!r}")

        n = len(key)
        hits = [i for i in range(len(words) - n + 1) if words[i : i + n] == key]
        need(len(hits) == 1, f"{label} expected one occurrence, found {len(hits)}")
        first = hits[0]
        for cue in cues[owners[first] : owners[first + n - 1] + 1]:
            for shot in ep.shots:
                start, end = max(cue.start, shot.start), min(cue.end, shot.end)
                if start < end and shot.id not in allowed:
                    leaks.append(
                        f"{label} cue [{cue.start},{cue.end}) overlaps {shot.id} "
                        f"at [{start},{end}), allowed {allowed}"
                    )
    need(not leaks, "\n".join(leaks))
