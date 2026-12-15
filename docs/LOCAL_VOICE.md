# Audition an original voice locally

The two stories use text directions and a written performance script. The optional [VoiceDesign program](../studio/voice_design.py) takes no speaker sample, API key or remote synthesis service. It writes into a new audition folder and never promotes a performance to the editor. For a film rebuild, skip this step and run `python -m studio mix` with the recorded take.

## Keep synthesis in its own environment

Our test used an RTX 4090, Python 3.12.3 and bfloat16 inference with PyTorch SDPA. The code path here targets CUDA. The regular edit and rebuild environment excludes Torch and the model weights. For a new installation, use a separate virtual environment with [PyTorch for your CUDA runtime](https://pytorch.org/get-started/locally/) and [Qwen TTS](https://pypi.org/project/qwen-tts/0.1.1/). These are the key versions of our installation. Install the operating system's SoX tools if required for audio support.

```sh
uv venv --python 3.12 build/voice-env
source build/voice-env/bin/activate
uv pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu128
uv pip install qwen-tts==0.1.1 numpy==2.3.5 soundfile==0.14.0 transformers==4.57.3 accelerate==1.12.0 huggingface-hub==0.36.2
```

The [publisher's pinned model](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign/tree/5ecdb67327fd37bb2e042aab12ff7391903235d3) includes a tokenizer. Its model card lists Apache 2.0. Download only the files named in the [digest list](../assets/voice/qwen-design.json) to a clean local folder. Allow about 4.6 GB for the model, plus the environment and download cache.

```sh
export PIKA_VOICE_MODEL="$PWD/build/voice-model"
python - <<'PY'
from huggingface_hub import snapshot_download
from studio.voice_design import MANIFEST, MODEL, REVISION
from studio.project import read
from os import environ
snapshot_download(repo_id=MODEL, revision=REVISION,
    allow_patterns=list(read(MANIFEST)["sha256"]), local_dir=environ["PIKA_VOICE_MODEL"])
PY
python -m studio.voice_design --model-dir "$PIKA_VOICE_MODEL" --check
```

You can transfer the verified directory to an offline editing machine. The audition rechecks the digests, loads the files locally and sets the Hugging Face client to offline mode. Each reading needs a new folder. The generator shares the GPU with Blender, so finish a render batch before starting a take.

## Direct a new read

Start with one difficult line. Keep the seed constant while changing the direction, then try two seeds with the stronger direction. Compare at the same perceived volume against the same pictures. Save the final performance as audio. With a generative voice even seemingly small changes can alter the pitch, pacing and identity.

```sh
mkdir -p build/readings
printf '%s\n' 'Ruth Belville sold time.' > build/readings/hook.txt
printf '%s\n' 'A warm adult British reporter, intrigued by an unlikely job. Allow a short pause before time. Natural quiet studio sound.' > build/readings/direction.txt
python -m studio.voice_design --model-dir "$PIKA_VOICE_MODEL" \
  --profile episodes/habakkuk/voice/take.json \
  --text build/readings/hook.txt --direction build/readings/direction.txt \
  --seed 472034 --out build/readings/clock_a
```

The profile stores the spoken words, character description, language and sampling settings. Omitting a text or direction override uses the profile's value. Keep an eye on `max_new_tokens` for long scripts. Listen through the last syllable and check the beginning of the file for missing consonants. The audition receipt identifies the unreviewed files and the local packages. Reusing a filename or a seed cannot certify that two takes match.

For a selected full reading, copy the chosen `take.flac` and `take.json` into the new episode's voice folder. [Align the dry recording](align.md) using the matching `spoken.txt`. Work through [the transcript and timing review](VOICE.md) before changing the mix, captions or camera. Keep a speaker's identity, the rights to voice recordings and the disclosure decision in your production notes.

## Repeating the performances

On 15 December 2026 we regenerated the complete readings using their saved profiles. Each new FLAC had the same SHA-256 as the take in the edit. The check used the environment above. Other GPU or package combinations may change the result.

| Profile | 24 kHz mono samples | Seconds | FLAC SHA-256 |
| --- | ---: | ---: | --- |
| [Habakkuk · photo and lake](../episodes/habakkuk/edits/feature/voice/take.json) | 1,440,000 | 60.00 | `2f08c8b28e4b3c674e10e1bf56741d8087e61199e3b8ed2682f6d8e0b12b7870` |
| [Habakkuk](../episodes/habakkuk/voice/take.json) | 1,562,880 | 65.12 | `10d4e1110f43cf67d203572d3e3ff1b0455addee51475bca20c0aebd4dbd1c99` |
| [Habakkuk · 45 s](../episodes/habakkuk/edits/short/voice/take.json) | 1,244,160 | 51.84 | `1aa13c2a440a1d429592b6dd1266fa61354dd8c5b9dcccb7eac3f1771caa8a76` |
| [Greenwich](../episodes/greenwich/voice/take.json) | 362,880 | 15.12 | `9c3ebbb425b798eca394556816ff6dd18efded9d87be1a1856fccee886b105b0` |

Each duration refers to the recording. Pause edits and the surrounding mix set the film's duration.

```sh
for film in habakkuk habakkuk/edits/feature habakkuk/edits/short greenwich; do
  python -m studio.voice_design --model-dir "$PIKA_VOICE_MODEL" \
    --profile "episodes/$film/voice/take.json" --out "build/replay/$film" &&
  cmp "episodes/$film/voice/take.flac" "build/replay/$film/take.flac" || exit 1
done
```
