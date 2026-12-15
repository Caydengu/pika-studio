# Offline English narration timing

Align the exact dry take `voice/take.flac` to the words spoken on that take. Keep its original pauses and leading silence. The input transcript should match `voice/take.json` including any spelling used to guide pronunciation. Save the output as `voice/timings.json`. Listen through and check names, numbers and consonants before recording the review with `python -m studio --episode NAME transcript --record`.

The mix applies `voice/edits.json` to both the dry words and the dry take. Set captions and picture changes against the resulting `build/NAME/audio/voice.words.json`. A change to the pause cuts needs a new mix. A replacement, stretch or trim of the original source audio needs a new alignment first. Feeding the conformed timings back into the dry folder would move the words twice.

From the project root, in a Python environment with the packages and model below, run

```bash
python -m studio.align AUDIO.wav TRANSCRIPT.txt --out TIMES.json
```

The command defaults to three CPU workers for Torch tensor operations. Use `--threads 1` through `--threads 4` to adjust it. The script never requests a GPU or contacts an inference service. It accepts a single 0.1–120 second English take, mono or stereo, and averages channels to mono. Use a separate file for each section of a longer recording to bound CPU memory. Avoid phase-inverted stereo. Supply a UTF-8 transcript of the words actually spoken. A UTF-8 byte-order mark is allowed.

## One-time setup

The tested stack uses Python 3.12.3, torch 2.8.0, torchaudio 2.8.0, NumPy 2.3.5 and SoundFile 0.14.0. A CPU-only installation is sufficient. Create a separate environment if the editor does not already have these dependencies. These commands show a Linux setup with an external weight cache. Use the same `TORCH_HOME` on future runs. Keep the checkpoint outside the project.

```bash
python3.12 -m venv "$HOME/.venvs/english-alignment"
source "$HOME/.venvs/english-alignment/bin/activate"
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0 torchaudio==2.8.0
python -m pip install numpy==2.3.5 soundfile==0.14.0
export TORCH_HOME="${XDG_CACHE_HOME:-$HOME/.cache}/torch"
dir="$TORCH_HOME/hub/checkpoints"
mkdir -p "$dir"
file=wav2vec2_fairseq_base_ls960_asr_ls960.pth
digest=488fd4f16de84438ffc945334278c1b9fb9b7159a806c1080b16111a958c945d
curl -fL "https://download.pytorch.org/torchaudio/models/$file" -o "$dir/$file.partial" &&
  printf '%s  %s\n' "$digest" "$dir/$file.partial" | sha256sum -c - &&
  mv "$dir/$file.partial" "$dir/$file"
```

For an air-gapped workstation, provision the Python environment and transfer the same verified checkpoint before running. The aligner checks its SHA-256 locally and fails on a missing or mismatched file. The digest above was measured on the file obtained from PyTorch. The model is excluded from the project.

The [TorchAudio WAV2VEC2_ASR_BASE_960H bundle](https://docs.pytorch.org/audio/stable/generated/torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H.html) uses a base Wav2Vec 2.0 network trained on English LibriSpeech audio and fine-tuned for recognition on the 960-hour dataset. TorchAudio identifies the model as [MIT-licensed](https://github.com/pytorch/fairseq/blob/ce6c9eeae163ac04b79539c78e74f292f29eaa18/LICENSE). This implementation reads the [official weights](https://download.pytorch.org/torchaudio/models/wav2vec2_fairseq_base_ls960_asr_ls960.pth) with weights-only loading and removes unused Fairseq dictionary slots 1, 2 and 3 from the output head, matching the TorchAudio English bundle. The CTC alignment algorithm is implemented locally in NumPy.

## Interpreting the output

The output is one JSON array in reading order. For example, the second pilot includes the following record.

```json
[
  {"word": "two-thousand-foot", "start": 18.3525, "end": 19.2925, "score": 1.0}
]
```

- **word** is the original whitespace-delimited token with capitalization, apostrophes, punctuation and hyphens preserved. The JSON has one element per token in the source transcript. Standalone punctuation is retained as an unvoiced zero-length marker of score zero at the preceding end, or at zero if it opens the transcript.
- **start** and **end** are seconds from sample zero of the input file. Adjacent words never overlap. Gaps can be meaningful pauses. Preserve them when moving words into larger phrases. Keep the original seconds until the last edit stage. At 24 fps, use the nearest frame to the start of the next word for a shared caption boundary.
- **score** averages the peak acoustic probability of each aligned letter in the normalized token. Blanks and separators are excluded. A score of 1.0 can mean a high value rounded to four decimals. This is a diagnostic, not a probability of correct pronunciation, timing or transcription. The CLI identifies scores below 0.65 on standard error. Listen around every low score, number, proper noun and major cut. A forced alignment can still assign a time to an omitted word.

### How to read a difficult match

The aligner resamples to 16 kHz. Each emission has a 25 ms acoustic receptive field and a 20 ms step. A Viterbi pass matches a character sequence with explicit blank states. Repeated adjacent letters require an intervening blank. The local path search floors log probabilities at −10 to cap the influence of misspellings. The reported score uses the original model probabilities. The first and last aligned characters with peak support of at least 0.05 anchor a word. If no characters qualify, all assigned characters are used and the score should be treated as suspect.

The intervals extend up to 75 ms before the first anchor and 105 ms after the last, capped at the midpoint toward the next word and the clip boundaries. This avoids stretching a label across a long pause. The four decimal digits make repeated edits stable. Real precision is far coarser than a millisecond. Audition disputed boundaries with 0.25 seconds of handles on each side. For a held vowel or final consonant, correct against the waveform before using an interval for an audio cut.

### Pronunciation and spelling

Only the target fed to CTC changes. The original written token remains the display text.

| Transcript form | Alignment target |
|---|---|
| `1942,` or `1943` | NINETEEN FORTY TWO or NINETEEN FORTY THREE |
| `two-thousand-foot`, `2,000-foot` | TWO THOUSAND FOOT |
| `pie-crete`, `Piecrete`, `Pykrete`, `Pycrete` | PIE CRETE |
| `Habakkuk`, `Habbakuk`, `Huh-back-uck` | HABAKKUK |
| `Canada’s` | CANADA'S |

Other integers below a million use English cardinal readings without “and.” Ordinary hyphen compounds become multiple acoustic words within one display token. For dates with another reading, decimals, abbreviations, currencies or exceptional names, add a direct entry to `ALIASES` in `studio/align.py` or supply an accurately spoken transcript and reconcile display text later. Avoid rewriting a dubious name into whatever an automatic recognizer guessed. An alignment score should expose that uncertainty.

## Pilot checks

Two original 24 kHz dry takes were aligned using the CPU path. Both returned all source tokens in order. Each duration was read from its WAV. All voiced intervals were positive, monotonic and within the file. The same two timing arrays were independently reproduced from emissions generated by TorchAudio's stock bundle loader. This validates model loading and repeatability. No human-annotated word-boundary dataset was used.

| Take | Clip length | Tokens | Mean score | Name interval | Name score |
|---|---:|---:|---:|---|---:|
| Pilot 1, bay | 41.20 s | 98 | 0.9844 | 19.5025–20.3175 s | 0.5827 |
| Pilot 2, bay | 39.20 s | 96 | 0.9808 | 17.5525–17.8925 s | 0.2958 |

Only the project name fell below 0.65 on either take. Listening to 15–22 seconds confirmed that the narrations pronounce it differently. Review the chosen take before locking the caption. A spelling correction alone does not change the audio.
