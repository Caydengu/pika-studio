"""Optional offline English word timing for short narration takes. See docs/align.md."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

import numpy as np


CHECKPOINT = "wav2vec2_fairseq_base_ls960_asr_ls960.pth"
SHA256 = "488fd4f16de84438ffc945334278c1b9fb9b7159a806c1080b16111a958c945d"
MODEL_URL = "https://download.pytorch.org/torchaudio/models/" + CHECKPOINT
# These spellings affect only alignment. Output always uses the source token.
ALIASES = {
    "1942": "NINETEEN FORTY TWO",
    "1943": "NINETEEN FORTY THREE",
    "PIECRETE": "PIE CRETE",
    "PIE-CRETE": "PIE CRETE",
    "PYKRETE": "PIE CRETE",
    "PYCRETE": "PIE CRETE",
    "HABAKKUK": "HABAKKUK",
    "HABBAKUK": "HABAKKUK",
    "HUH-BACK-UCK": "HABAKKUK",
    "TWO-THOUSAND-FOOT": "TWO THOUSAND FOOT",
}
SMALL = (
    "ZERO ONE TWO THREE FOUR FIVE SIX SEVEN EIGHT NINE TEN ELEVEN TWELVE "
    "THIRTEEN FOURTEEN FIFTEEN SIXTEEN SEVENTEEN EIGHTEEN NINETEEN"
).split()
TENS = "ZERO TEN TWENTY THIRTY FORTY FIFTY SIXTY SEVENTY EIGHTY NINETY".split()


def number(value: int) -> str:
    if value < 20:
        return SMALL[value]
    if value >= 1_000_000:
        raise ValueError("Spell out numbers of a million or more in the transcript.")
    for scale, label in [(1000, " THOUSAND"), (100, " HUNDRED"), (10, "")]:
        if value >= scale:
            high, low = divmod(value, scale)
            left = (TENS[high] if scale == 10 else number(high)) + label
            return left + (" " + number(low) if low else "")


def spoken(token: str) -> str:
    s = unicodedata.normalize("NFKD", token.upper().replace("’", "'").replace("‘", "'"))
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub("[‐‑‒–—]", "-", s).strip(".,:;!?()[]{}“”'\"…")
    s = re.sub(r"(?<=\d),(?=\d{3}(?:\D|$))", "", s)
    if s in ALIASES:
        return ALIASES[s]
    s = s.replace("&", " AND ").replace("%", " PERCENT ")
    parts = re.findall(r"[A-Z]+(?:'[A-Z]+)*|[0-9]+", s)
    if not parts and any(c.isalnum() for c in token):
        raise ValueError(f"Unsupported non-English token {token!r}.")
    return " ".join(ALIASES.get(p) or (number(int(p)) if p.isdigit() else p) for p in parts)


def emissions(audio: Path, threads: int):
    import soundfile as sf
    import torch
    import torchaudio

    torch.set_num_threads(threads)
    torch.set_num_interop_threads(1)
    bundle = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H
    path = Path(torch.hub.get_dir()) / "checkpoints" / CHECKPOINT
    if not path.is_file():
        raise FileNotFoundError(
            f"Offline checkpoint missing at {path}. Provision {MODEL_URL} first. See docs/align.md."
        )
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != SHA256:
            raise ValueError(f"Unexpected SHA-256 for {path}. Check the model source.")
    x, rate = sf.read(audio, dtype="float32", always_2d=True)
    duration = len(x) / rate
    if not 0.1 <= duration <= 120:
        raise ValueError("Use 0.1–120 seconds of dry narration per pass.")
    x = x.mean(axis=1)
    if not np.isfinite(x).all() or np.abs(x).max() < 1e-6:
        raise ValueError("Recording contains no usable signal.")
    with torch.inference_mode():
        wave = torch.from_numpy(x).unsqueeze(0)
        if rate != bundle.sample_rate:
            wave = torchaudio.functional.resample(wave, rate, bundle.sample_rate)
        # Explicit CPU, local state dict and weights-only loading. Never download at runtime.
        model = torchaudio.models.wav2vec2_base(aux_num_out=len(bundle.get_labels()))
        weights = torch.load(path, map_location="cpu", weights_only=True)
        # Mirror the English torchaudio bundle. Fairseq slots 1–3 are unused.
        for key in ("aux.weight", "aux.bias"):
            weights[key] = torch.cat((weights[key][:1], weights[key][4:]))
        model.load_state_dict(weights)
        del weights
        model.eval()
        logits, _ = model(wave)
        return logits[0].log_softmax(-1).numpy(), bundle.get_labels(), duration


def ctc_path(logp, targets):
    """Viterbi path on blanks interleaved with labels. Repeats require a blank."""
    steps = len(logp)
    states = np.zeros(2 * len(targets) + 1, dtype=np.int32)
    states[1::2] = targets
    skip = np.zeros(len(states), dtype=bool)
    skip[3::2] = targets[1:] != targets[:-1]
    back = np.zeros((steps, len(states)), dtype=np.uint8)
    prev = np.full(len(states), -np.inf, dtype=np.float32)
    prev[0] = 0
    # Bound the cost of a spelling mismatch so it cannot drag an entire phrase
    # across a real pause. Scoring below uses the original, unclipped posteriors.
    local = np.maximum(logp, -10.0)
    for i, frame in enumerate(local):
        best = prev.copy()
        advance = prev[:-1] > best[1:]
        back[i, 1:] = advance
        np.maximum(best[1:], prev[:-1], out=best[1:])
        jump = skip[2:] & (prev[:-2] > best[2:])
        back[i, 2:][jump] = 2
        best[2:][jump] = prev[:-2][jump]
        prev = best + frame[states]
    state = len(states) - 2 + int(prev[-1] > prev[-2])
    if not np.isfinite(prev[state]):
        raise ValueError("Transcript cannot fit the audio. Check recording and text.")
    path = np.empty(steps, dtype=np.int32)
    for i in range(steps - 1, -1, -1):
        path[i] = state
        state -= int(back[i, state])
    return path


def align(logp, labels, duration, transcript):
    tokens = transcript.split()
    chars, owners = [], []
    for i, token in enumerate(tokens):
        form = spoken(token)
        if not form:
            continue
        if chars:
            chars.append("|")
            owners.append(-1)
        for c in form.replace(" ", "|"):
            chars.append(c)
            owners.append(i if c != "|" else -1)
    if not chars:
        raise ValueError("No English words found in the transcript.")
    ids = np.array([labels.index(c) for c in chars])
    path = ctc_path(logp, ids)
    # Extract per-character acoustic evidence. Spaces and blanks are never scored.
    by_word = [[] for _ in tokens]
    for i, owner in enumerate(owners):
        if owner < 0:
            continue
        start, stop = np.searchsorted(path, [2 * i + 1, 2 * i + 2])
        confidence = float(np.exp(logp[start:stop, ids[i]].max()))
        by_word[owner].append((int(start), int(stop), confidence))
    rows = []
    last = None
    for token, evidence in zip(tokens, by_word):
        row = dict(word=token, start=0.0, end=0.0, score=0.0)
        rows.append(row)
        if not evidence:
            continue
        # Convolution receptive field is 400 samples, stride 320 at 16 kHz.
        # Use a frame's center, then cap the extension into neighboring silence.
        anchors = [v for v in evidence if v[2] >= 0.05] or evidence
        left = 0.0125 + 0.020 * anchors[0][0]
        right = 0.0125 + 0.020 * (anchors[-1][1] - 1)
        row.update(
            start=max(0.0, left - 0.075),
            end=min(duration, right + 0.105),
            score=round(float(np.mean([v[2] for v in evidence])), 4),
        )
        if last is not None:
            previous, prev_right = last
            middle = (prev_right + left) * 0.5
            previous["end"] = min(previous["end"], middle)
            row["start"] = max(row["start"], middle)
        last = row, right
    cursor = 0.0
    for row, evidence in zip(rows, by_word):
        if not evidence:  # punctuation-only token, keep the original token count
            row["start"] = row["end"] = cursor
        row["start"] = round(row["start"], 4)
        row["end"] = min(duration, round(row["end"], 4))
        cursor = row["end"]
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("audio", type=Path)
    p.add_argument("transcript", type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--threads", type=int, choices=[1, 2, 3, 4], default=3)
    args = p.parse_args()
    if args.out.resolve() in {args.audio.resolve(), args.transcript.resolve()}:
        p.error("Choose a separate output file.")
    text = args.transcript.read_text(encoding="utf-8-sig")
    rows = align(*emissions(args.audio, args.threads), text)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    weak = [f"{r['word']}@{r['start']:.2f}" for r in rows if r["score"] < 0.65]
    print(f"{len(rows)} tokens, {len(weak)} below 0.65. " + " ".join(weak), file=sys.stderr)


if __name__ == "__main__":
    main()
