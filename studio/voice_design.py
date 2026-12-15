"""Audition a text-directed original narrator with the optional, local Qwen model.

The production mix reads a checked-in dry take. No generation occurs on rebuild.
See docs/LOCAL_VOICE.md for setup and for the separate editorial review.
"""

import argparse
from importlib.metadata import version
import math
import os
from pathlib import Path
import random
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from .project import ROOT, NAME, digest, need, read, write

MODEL = "Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign"
REVISION = "5ecdb67327fd37bb2e042aab12ff7391903235d3"
MANIFEST = ROOT / "assets/voice/qwen-design.json"


def verify_model(folder):
    """Check the local source of weights and tokenizer before loading Torch."""
    values = read(MANIFEST)
    need(values["model"] == MODEL and values["revision"] == REVISION, "Wrong checkpoint manifest")
    expected = values["sha256"]
    for rel, h in expected.items():
        p = folder / rel
        need(p.is_file() and digest(p) == h, f"Missing or different model file {rel}")
    # Loading is local. Leave no ambiguity from custom configs or adapter weights.
    extras = {
        p.relative_to(folder).as_posix()
        for p in folder.rglob("*")
        if p.is_file()
        and not any(part.startswith(".") for part in p.relative_to(folder).parts)
        and p.suffix.lower() not in {".md", ".png", ".jpg"}
    } - expected.keys()
    need(not extras, f"Use a clean checkpoint directory. Unexpected files {sorted(extras)}")
    return expected["model.safetensors"]


def performance(profile, *, text=None, instruction=None, seed=None):
    need(isinstance(profile, dict), "Expected a voice direction object")
    name = profile.get("name", "narrator")
    need(isinstance(name, str) and NAME.fullmatch(name), "Give the voice a short lowercase handle")
    need(profile.get("language", "English") == "English", "Use English for the current alignment pass")
    need(
        profile.get("model", MODEL) == MODEL and profile.get("revision", REVISION) == REVISION,
        "Choose a VoiceDesign profile at the pinned revision",
    )
    seed = profile.get("seed") if seed is None else seed
    need(type(seed) is int and 0 <= seed < 2**32, "Use a 32-bit integer seed")
    result = dict(name=name, seed=seed)
    for key, value in (("text", text), ("instruct", instruction)):
        value = profile.get(key) if value is None else value
        need(isinstance(value, str) and value.strip(), f"Supply {key}")
        result[key] = value.strip()
    result["language"] = "English"
    tokens = profile.get("max_new_tokens", 1500)
    need(type(tokens) is int and 1 <= tokens <= 2500, "Check the speech token limit")
    result["max_new_tokens"] = tokens
    for key, default in (("temperature", 0.84), ("subtalker_temperature", 0.88)):
        value = profile.get(key, default)
        need(type(value) in (int, float) and math.isfinite(value) and 0 < value <= 2, f"Check {key}")
        result[key] = value
    return result


def _voice(folder, options):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
    os.environ["TOKENIZERS_PARALLELISM"] = "false"
    import torch
    from qwen_tts import Qwen3TTSModel

    need(
        torch.cuda.is_available() and torch.cuda.is_bf16_supported(), "This setup uses CUDA and bfloat16"
    )
    torch.set_num_threads(3)
    model = Qwen3TTSModel.from_pretrained(
        str(folder),
        local_files_only=True,
        device_map="cuda:0",
        dtype=torch.bfloat16,
        attn_implementation="sdpa",
    )
    seed = options["seed"]
    torch.manual_seed(seed)
    np.random.seed(seed)
    random.seed(seed)
    args = {k: v for k, v in options.items() if k not in {"name", "seed"}}
    with torch.inference_mode():
        clips, rate = model.generate_voice_design(**args)
    need(len(clips) == 1, "Expected one reading")
    environment = {
        key: version(key) for key in ("qwen-tts", "torch", "transformers", "soundfile", "numpy")
    }
    return np.asarray(clips[0], dtype=np.float32), int(rate), environment


def generate(folder, options, dest):
    folder, dest = Path(folder).resolve(), Path(dest).absolute()
    need(not dest.exists() and not dest.is_symlink(), "Choose a fresh audition folder")
    need(not dest.resolve().is_relative_to(folder), "Keep auditions outside the model")
    checksum = verify_model(folder)
    samples, rate, environment = _voice(folder, options)
    need(
        samples.ndim == 1
        and rate > 0
        and len(samples) > 0
        and np.isfinite(samples).all()
        and 0.001 < float(np.max(np.abs(samples))) < 1,
        "Expected an audible, unclipped mono recording",
    )
    dest.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=dest.parent, prefix=".listen-") as temp:
        new = Path(temp) / "reading"
        new.mkdir()
        sf.write(new / "take.flac", samples, rate, subtype="PCM_24")
        write(
            new / "take.json",
            dict(
                **options,
                seconds=len(samples) / rate,
                sample_rate=rate,
                model=MODEL,
                model_sha256=checksum,
                revision=REVISION,
            ),
        )
        (new / "spoken.txt").write_text(options["text"] + "\n", encoding="utf-8")
        write(
            new / "audition.json",
            dict(
                packages=environment,
                files={f.name: digest(f) for f in sorted(new.iterdir())},
                model_manifest_sha256=digest(MANIFEST),
                status="unreviewed",
            ),
        )
        need(not dest.exists() and not dest.is_symlink(), "Audition folder changed. Use another name")
        new.rename(dest)
    return dest


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model-dir", type=Path, required=True)
    p.add_argument("--profile", type=Path)
    p.add_argument("--text", type=Path, help="UTF-8 performance script")
    p.add_argument("--direction", type=Path, help="UTF-8 voice and delivery notes")
    p.add_argument("--seed", type=int)
    p.add_argument("--out", type=Path)
    p.add_argument("--check", action="store_true", help="Verify the checkpoint only")
    a = p.parse_args(argv)
    if a.check:
        print(verify_model(a.model_dir))
        return
    if not a.profile or not a.out:
        p.error("Supply --profile and --out to audition")
    options = performance(
        read(a.profile),
        text=a.text.read_text(encoding="utf-8-sig") if a.text else None,
        instruction=a.direction.read_text(encoding="utf-8-sig") if a.direction else None,
        seed=a.seed,
    )
    out = generate(a.model_dir, options, a.out)
    print(out / "take.flac")


if __name__ == "__main__":
    main()
