"""Offline request previews and explicitly opt-in, single-request audio auditions."""

from __future__ import annotations

import argparse
import hashlib
import http.client
import io
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path


# Fixed public copy only. No reading from a project, microphone or user-supplied file.
READS = {
    "hook": "Britain once planned to build an aircraft carrier... out of ice.",
    "names": (
        "They called it pie-crete. Project Habakuk would put a runway nearly "
        "two thousand feet long in that gap."
    ),
    "ending": "The ice melted. Divers found the wreck at the bottom of Patricia Lake.",
}
EFFECTS = {
    "crack": (
        1.6,
        "One sharp fissure opens in a thick slab of lake ice, then a few tiny dry "
        "splinters settle. Close perspective. No voices or music.",
    ),
    "roof": (
        3.0,
        "A gentle lap of cold lake water against a timber post, followed by a single "
        "small wooden creak. Quiet open air. No voices or music.",
    ),
    "dive": (
        3.5,
        "Underwater in a still mountain lake. A few close bubbles drift upward, then "
        "a faint low creak from submerged timber fades away. No voices or music.",
    ),
}
DIRECTION = (
    "Tell a friend about a surprising historical discovery. Warm, conversational, "
    "clear and intimate. A little wonder, with quiet restraint at the end."
)
OPENAI_END = "2027-01-06"
MAX_BYTES = 8 * 1024 * 1024


class AuditionError(Exception):
    """A safe-to-display diagnostic. Never include server bodies or credentials."""


def plan(target, cue, voice=None):
    """Construct the public preview without consulting credentials or making a request."""
    if target not in ("openai", "eleven", "sfx"):
        raise AuditionError("Unknown audition target.")
    if voice is not None and (target != "openai" or voice not in ("marin", "cedar")):
        raise AuditionError("--voice is for the OpenAI built-in voices marin and cedar only.")
    if cue not in (EFFECTS if target == "sfx" else READS):
        raise AuditionError("Use hook, names or ending for speech, and crack, roof or dive for effects.")
    if target == "openai":
        return {
            "host": "api.openai.com",
            "path": "/v1/audio/speech",
            "body": {
                "model": "gpt-4o-mini-tts",
                "voice": voice or "marin",
                "input": READS[cue],
                "instructions": DIRECTION,
                "response_format": "wav",
            },
            "format": "wav",
            "scheduled_shutdown": OPENAI_END,
        }
    if target == "eleven":
        path = "/v1/text-to-speech/{VOICE_ID}"
        body = {"text": READS[cue], "model_id": "eleven_v4"}
    else:
        duration, prompt = EFFECTS[cue]
        path = "/v1/sound-generation"
        body = {"text": prompt, "duration_seconds": duration, "model_id": "eleven_text_to_sound_v3"}
    return {
        "host": "api.elevenlabs.io",
        "path": path + "?output_format=mp3_44100_128",
        "body": body,
        "format": "mp3",
    }


def _https(request, key, voice_id):
    # Fixed origins, certificate verification, no redirect handler, no automatic retries.
    is_wav = request["format"] == "wav"
    mime = {"audio/wav", "audio/x-wav", "audio/wave"} if is_wav else {"audio/mpeg", "audio/mp3"}
    headers = {"Content-Type": "application/json", "Accept": "audio/wav" if is_wav else "audio/mpeg"}
    if is_wav:
        headers["Authorization"] = "Bearer " + key
    else:
        headers["xi-api-key"] = key
    body = json.dumps(request["body"], ensure_ascii=True).encode("utf-8")
    conn = http.client.HTTPSConnection(request["host"], timeout=75)
    try:
        conn.request("POST", request["path"].replace("{VOICE_ID}", voice_id), body=body, headers=headers)
        response = conn.getresponse()
        if response.status != 200:
            raise AuditionError(f"Provider returned HTTP {int(response.status)}. No retry.")
        content_type = response.getheader("Content-Type", "").split(";")[0].strip().lower()
        if content_type not in mime:
            raise AuditionError("Unexpected audio MIME type.")
        size = response.getheader("Content-Length")
        if size is not None and not (size.isdecimal() and 0 < int(size) <= MAX_BYTES):
            raise AuditionError("Response length out of bounds.")
        data = response.read(MAX_BYTES + 1)
        if not data or len(data) > MAX_BYTES or (size is not None and len(data) != int(size)):
            raise AuditionError("Empty, incomplete or oversized response.")
        return data
    finally:
        conn.close()


def _audio(data, fmt):
    import numpy as np
    import soundfile as sf

    with sf.SoundFile(io.BytesIO(data)) as src:
        allowed = {"WAV", "WAVEX"} if fmt == "wav" else {"MP3"}
        if (
            src.format not in allowed
            or src.channels not in (1, 2)
            or not 8000 <= src.samplerate <= 96000
        ):
            raise AuditionError("Unexpected audio container, channels or sample rate.")
        if fmt == "mp3" and src.samplerate != 44100:
            raise AuditionError("Wrong MP3 sample rate.")
        limit = src.samplerate * 30
        samples = src.read(limit + 1, dtype="float32")
        if not 0.1 * src.samplerate <= len(samples) <= limit:
            raise AuditionError("Unexpected audio duration.")
        if not np.isfinite(samples).all() or np.max(np.abs(samples)) < 1e-5:
            raise AuditionError("Audio is silent or invalid.")
        return {
            "rate": src.samplerate,
            "channels": src.channels,
            "seconds": len(samples) / src.samplerate,
        }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("target", choices=("openai", "eleven", "sfx"))
    parser.add_argument("cue", choices=(*READS, *EFFECTS))
    parser.add_argument("--voice", choices=("marin", "cedar"))
    parser.add_argument(
        "--out", type=Path, help="A new directory under an existing parent, for submission only"
    )
    parser.add_argument("--submit", action="store_true", help="Send one potentially billable generation")
    args = parser.parse_args(argv)
    try:
        request = plan(args.target, args.cue, args.voice)
        if not args.submit:
            print(json.dumps({"offline": True, "method": "POST", **request}, indent=2))
            return 0
        if args.out is None:
            raise AuditionError("--submit requires --out pointing to a new directory.")
        if args.target == "openai" and datetime.now(timezone.utc).date().isoformat() >= OPENAI_END:
            raise AuditionError(
                "Speech API retirement date reached. Review current provider documentation."
            )
        name = "OPENAI_API_KEY" if args.target == "openai" else "ELEVENLABS_API_KEY"
        key = os.environ.get(name, "")
        if not re.fullmatch(r"[!-~]{1,512}", key):
            raise AuditionError(f"Missing or invalid {name}.")
        voice_id = ""
        if args.target == "eleven":
            voice_id = os.environ.get("ELEVENLABS_VOICE_ID", "")
            if not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", voice_id):
                raise AuditionError("Missing or invalid ELEVENLABS_VOICE_ID.")
        # Reserve before the only potentially billable operation, never merge or overwrite.
        try:
            args.out.mkdir(mode=0o700)
        except OSError:
            raise AuditionError("Could not reserve a new output directory. No request sent.") from None
        try:
            data = _https(request, key, voice_id)
            stats = _audio(data, request["format"])
            receipt = {
                "target": args.target,
                "cue": args.cue,
                "request": request,
                "received_utc": datetime.now(timezone.utc).isoformat(),
                "sha256": hashlib.sha256(data).hexdigest(),
                **stats,
            }
            with (args.out / ("preview." + request["format"])).open("xb") as f:
                f.write(data)
            with (args.out / "receipt.json").open("x", encoding="utf-8") as f:
                json.dump(receipt, f, indent=2)
        except AuditionError:
            raise
        except Exception:
            # Network, decoding and OS exceptions can contain request or response details.
            raise AuditionError(
                "Audition could not be completed. Check provider usage before retrying."
            ) from None
        print("Saved the separate preview and receipt. Review rights before publishing.")
        return 0
    except AuditionError as exc:
        print(str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
