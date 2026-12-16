# Check an editor’s mix against the film

Start with the [sound ZIP](DELIVERY.md#pack-the-edit-sources) for the exact edit. Solo **master.wav**. That is the intended sound. To work on the tracks, mute the master and align each of the remaining WAVs at sample zero. Use their original stereo positions, unity gain and 48 kHz. Leave automatic normalization, time stretching and channel conversion off. Export the entire edit to a stereo float WAV with no extra effects.

For a first pass before opening an editor, [audition the tracks on picture](MIXROOM.md) and check the spoken line in mono.

## Listen for a change

In the photo and lake edit, listen for the crack just after “Ice looked cheap,” then the sound of water leaving the high frequencies as the camera dives. Switch between the original mix and your export. If the level drops, check the sum settings. If the picture and sound drift apart, check the sample rate and the length of the export first.

From the studio checkout, point the command at a trusted copy of the ZIP. The first check needs neither a render cache nor a local mix.

```sh
python -m studio.null_test build/habakkuk/edits/feature/Habakkuk-feature-sound.zip \
  --episode habakkuk@feature --bounce build/editor.wav
```

- **sum_minus_master** measures what is left after subtracting the printed master from the four delivered tracks added together. The program checks the ZIP and compares its sound receipts against the current edit before decoding anything.
- **export_minus_master** compares the editor’s export to the print, sample for sample. The largest difference is located by channel, zero-based sample index and seconds. With silence after subtraction, `peak_dbfs` and `peak_position` are null. A level change, a one-sample offset or extra processing will leave a signal. Listen and inspect the timeline to identify the cause.
- **within_rounding_bound** applies only to the sum inside the ZIP. The print is 24-bit PCM and the separate tracks are 32-bit floats. With every track within full scale, allow one integer step for the print and a quarter of a step for each rounded float. This conservative bound allows two steps for four tracks. A sub-step difference can still change a file hash.

An export sent through an editor may use another summing order, dither or intentional changes. Its result is reported separately and has no automatic pass threshold. The check never aligns, trims or adjusts levels for a better score. It rejects a different clock or channel count.

## Reproduce the comparison

This example assumes that you have extracted the verified feature ZIP into `build/feature-sound`. Each input is stereo. Try the ordinary sum first.

```sh
s=build/feature-sound
ffmpeg -n -i "$s/dialogue.wav" -i "$s/foley.wav" -i "$s/score.wav" -i "$s/wire.wav" \
  -filter_complex 'amix=inputs=4:normalize=0' -c:a pcm_f32le build/editor.wav
```

Changing the filter to `amix=inputs=4:normalize=1` in a second file divides this full-length four-track sum by four. That reduces the output by 12.04 dB. We measured the peak of the difference against the film at −134.95 dBFS for the first export and −4.45 dBFS for the normalized export. Those two numbers measure the residual, not the loudness of the videos.

## Rebuild from the source recording

Use the project's lockfile. The production run used Python 3.12.3. Run the following from a fresh checkout, with the original sound package available.

```sh
uv sync --frozen --extra dev --python 3.12.3
source .venv/bin/activate
python -m studio --episode habakkuk@feature mix
python -m studio.null_test build/habakkuk/edits/feature/Habakkuk-feature-sound.zip \
  --episode habakkuk@feature --compare-build
```

Use `--exact` to require identical local WAV bytes. Exit code 1 means the archive sum exceeded the rounding bound or the requested exact comparison failed. Exit code 2 indicates invalid inputs. The check reads the archive, the local mix and the export in place. It does not generate another WAV.

## Results from the GitHub download

We downloaded [the source snapshot](https://github.com/Caydengu/pika-studio/tree/09ddc4a772d417534576170339b15c7c55f28295), checked the 427 files and executable bits against the Git tree and ran all 926 tests at that revision with Blender under both Python environments. Then we rebuilt subtitles and sound from the saved performances. See the [file hashes, sample comparisons and export settings](../review/benchmarks/sound-replay.json).

| Edit | Peak of track sum minus print | Python 3.12.3 | Python 3.11.16 |
|---|---:|---|---|
| Photo and lake | −136.43 dBFS | All five WAVs identical | Same master, four float tracks differ slightly |
| 45 seconds | −136.62 dBFS | All five WAVs identical | Same master and dialogue, three tracks differ slightly |
| 57-second source | −136.56 dBFS | All five WAVs identical | One right-channel print sample differs by one 24-bit step |
| The Woman Who Sold Time | −136.56 dBFS | All three WAVs identical | All three WAVs identical |

The 3.12 environment installed NumPy 2.5.5 and SciPy 1.18.1. The 3.11 environment installed NumPy 2.4.6 and SciPy 1.17.1. The largest change in a float track was 1/32 of one 24-bit step. The subtitle exports matched in all eight comparisons. These results apply to the two tested setups on one Linux machine. Use the distributed WAVs when the exact approved files are required.
