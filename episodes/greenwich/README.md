# The Woman Who Sold Time

A 16-second film you can adapt for your first studio project. A watch and a telephone tell a story about one woman's business. The camera moves between them on a single desk. The seconds hand and the rotary dial move to the same clock as the sounds.

## Play the edit

Run these commands from the repository root after [setup](../../README.md). The film is 384 frames at 24 fps. The 30% proof is 324 × 576. Choose `cpu` explicitly if you want the GPU free.

```sh
python -m studio --episode greenwich doctor
python -m studio --episode greenwich transcript
python -m studio --episode greenwich evidence
python -m studio --episode greenwich captions
python -m studio --episode greenwich mix
python -m studio --episode greenwich render --scale 30 --samples 14 --frames bookends
python -m studio --episode greenwich render --scale 30 --samples 14
python -m studio --episode greenwich cut --scale 30 --samples 14 --output build/clock.mp4
python -m studio --episode greenwich verify build/clock.mp4 --proof-scale 30
python -m studio.sync_report --episode greenwich --movie build/clock.mp4
```

To open a scene in Blender without rendering the whole film, use `python -m studio --episode greenwich render --shots seconds --frames none --blend`. Open the file in the printed directory. All shapes, type on the objects, lights and movements are native. No model download or runtime scripts are needed to move the hands.

## Reproduce the finished short

After the transcript, evidence, captions and mix steps above, omit the proof options to build the 1080 × 1920 version. Use a directory with room for the 384 frames. Run the verification commands before archiving the frames.

```sh
python -m studio --episode greenwich render --scale 100 --blend
python -m studio --episode greenwich cut --output build/Greenwich.mp4
python -m studio --episode greenwich cut --graphics-only --output build/Greenwich-graphics.mp4
python -m studio --episode greenwich verify build/Greenwich.mp4 --release captioned --check-frames
python -m studio --episode greenwich verify build/Greenwich-graphics.mp4 --release graphics-only --check-frames
python -m studio.caption_parity build/Greenwich.mp4 build/Greenwich-graphics.mp4 \
  --episode greenwich --require-receipts --out build/greenwich/parity.json
```

The release pair runs 16.00 seconds. The captioned file measured −15.75 LUFS integrated and about −1.89 dBTP after decoding. The [caption comparison](../../docs/CAPTION_CHECK.md) checked every frame and found no flagged rows. The mix has 768,000 samples per channel. To use a separate subtitle track, pair `Greenwich-graphics.mp4` with `Greenwich.srt`. There are no added editorial labels in this exercise.

The editable pack contains four independently opened Blender files. They are set to double resolution so that you can crop the watch and still read the moving seconds. For another copy of the pack, build the scenes without rendering pictures and follow [the packing instructions](../../docs/DELIVERY.md).

```sh
python -m studio --episode greenwich render --scale 200 --frames none --blend --device cpu
mkdir -p build/delivery
python -m studio.archive --episode greenwich --native --out build/delivery/Greenwich-native.zip
python -m studio.archive --episode greenwich --stems --out build/delivery/Greenwich-sound.zip
```

## The four cuts

| Frames | Picture | Cue |
| --- | --- | --- |
| 0–55 | The seconds dial fills the image. | Her name and what she sold. |
| 56–180 | The camera pulls away from a silver watch. | The Greenwich check, then the paying customers. |
| 181–290 | A different dial resolves into a telephone. | The dial returns from T and stops at frame 205. |
| 291–383 | The watch returns. Its hands reach noon at 361. | Ruth continued her rounds for another four years. |

The [scene module](scenes/desk.py) uses one desk for the four views. The prop coordinates are in millimetres. A uniform scale puts them into a metre-based scene. Each camera has one lens. Warm light comes through a pair of sash shadows. The seconds hand continues through the unseen interval. The [sound](edit/foley.py) changes from alternating ticks to the pulses of a rotary dial and back. BT records TIM as the number of the new service. We show just the first letter. The phone starts off the hook, with the finger wheel already wound, and releases eight clicks as it returns.

## Reuse the structure

1. Copy the folder to `episodes/your_slug`. Replace all spoken lines and their claim IDs in [episode.json](episode.json). Replace the [source notes](source/claims.json), including the account of what your pictures imply. The picture references for the telephone here have no spoken lines.
2. Start with a clean recording and [review its timing](../../docs/VOICE.md). The [performance profile](voice/take.json) documents the revised direction and the script used for this take. For another story, replace the script and direction together. Never carry over the transcript receipt for a new read.
3. Lay out shots on the master frame clock. Local Blender frames start at one. Keep each shot's inputs explicit, including imported prop modules. The last frame of each interval is excluded. Move the events, [caption cards](edit/captions.json) and any protected words together.
4. Replace the [set](scenes/desk.py) and sound. A minimal module exports `build(kind)` and assigns a scene camera. Use `"mix": {}` to hear narration alone. With sound, the episode's `edit/NAME.py` returns a stereo array for each named stem.
5. Check a short render, then a complete edit. Use [delivery checks](../../docs/DELIVERY.md) and [review the claims and performances](../../docs/EVIDENCE.md) on the actual cut.

## Editorial limits

[David Rooney’s account](https://blog.sciencemuseum.org.uk/ruth-belville-the-greenwich-time-lady/) establishes the family business, the same watch, the telephone competition and Ruth’s retirement. [Ruth’s description of her routine](https://www.royalobservatorygreenwich.org/articles.php?article=1245) distinguishes the weekly Greenwich check from how often she visited a particular subscriber. [BT’s retrospective](https://www.mynewsdesk.com/uk/bt/pressreleases/at-the-third-stroke-dot-dot-dot-bts-speaking-clock-will-be-80-years-old-1487393) specifies the London service. [The Royal Society of Medicine newsletter, page 5](https://www.rsm.ac.uk/media/5478151/rfs-2016-august.pdf#page=5) describes why people paid. They set their own clocks by the checked watch. This detail went into the second reading because two listeners understood the service differently after hearing the first.

The 3D objects are interpretive models based on [the Arnold chronometer](https://collection.sciencemuseumgroup.org.uk/objects/co8557880/spring-detent-watch-by-john-arnold-used-by-ruth-bellville-and-family-to-distribute-gmt-c-1834-1940-watch-detent) and [a contemporary telephone](https://collection.sciencemuseumgroup.org.uk/objects/co32788). The hands move continuously for the screen. The desk arrangement, time of day, dial sounds and the final coincidence at noon are original staging. The [audio credit](assets/sound/CREDITS.md) covers the synthetic narrator and the sound design.
