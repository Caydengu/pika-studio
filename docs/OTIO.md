# Review the edit as an offline OpenTimelineIO track

Use this when another editor needs the cut order, camera trims and historical references before receiving any pictures. The Pika episode remains the source of truth. The exported `.otio` is a single JSON document. Every clip points to a missing media reference by design. A player can show empty or offline clips.

## Export a review copy

After [studio setup](../README.md), use an unused output name. These examples need no additional package.

```sh
python -m studio.otio_out --episode habakkuk@breath --captions \
  --out build/habakkuk/edits/breath/Review.otio
python -m studio.otio_out --episode habakkuk --variant wide \
  --out build/habakkuk/Wide.otio
```

The first command includes the 34 caption cards. The second exports a different edition with its picture evidence and named events. Without `--captions`, the exporter also works immediately after [creating a sourced episode](START.md). It needs the same evidence as the [story board](BOARD.md), including any declared local archive copy for the hash check. It reads the camera and pacing records. It requires neither scene files nor a render cache.

For an `episode@edit`, keep the output under that edit’s own build directory. Use a direct path without symlinks or `..` segments. The exporter protects existing files, the episode sources and the frame folders. Each run checks the inputs again before writing. Nothing is imported back into the episode.

## Check two clocks

In the 60-second cut, the clip called `gap` starts 239 frames into the film. The first 77 frames of that camera have been trimmed. Selecting the clip’s first frame in the timeline must therefore select Blender camera frame 78. A source offset of 239 would point at a different moment.

| Clip | Film frames, zero-based, stop excluded | OTIO source start, zero-based | Duration in frames | Blender frames, one-based, both included |
|---|---:|---:|---:|---:|
| brooklyn | [121, 185) | 0 | 64 | 1–64 |
| gap | [239, 370) | 77 | 131 | 78–208 |
| afterspan | [660, 700) | 114 | 40 | 115–154 |
| linger | [1424, 1440) | 0 | 16 | 1–16 |

The [clip’s source range](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/44236713c1db295a6ffc66189ae98dbdfd0cb9c4/docs/tutorials/time-ranges.md#L34-L54) measures the retained portion of that camera. Its [range in its parent](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/44236713c1db295a6ffc66189ae98dbdfd0cb9c4/docs/tutorials/time-ranges.md#L81-L98) measures its position on the picture track. Add one to the zero-based camera position to find the local Blender frame. All times use the episode’s frame rate.

The track retains all **19** source clips. The timeline’s `metadata.pika.views` lists **18** views for this edit. Check the cut inside `pulp` at film frame 487 and the continuing move across `long` and `afterspan`. Inspect the green `macro` marker at the new view. A join between two clips can be a single move. See [the camera record](../episodes/habakkuk/edit/camera_cuts.json) and [the edit’s continuations](../episodes/habakkuk/edits/breath/edit/pacing.json).

## Read the notes

* At timeline level, `metadata.pika` gives the episode, variant, source episode, dimensions, clock, input hashes, view ranges, claims and active catalogue references. A claim has a reporting basis and links to source IDs. A reference gives the title, HTTPS location and where to look.
* On each [clip](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/44236713c1db295a6ffc66189ae98dbdfd0cb9c4/docs/tutorials/otio-serialized-schema.md#L289-L310), `metadata.pika` contains the original shot ID, `film_range`, `blender_frames`, historical status, purpose, interpretation and claim IDs. For an archival item it includes the declared credit, source identifier, hash, treatment, catalogue key and usage record. The local media path and direct copy field are omitted. An archival source interval, if given, is in source milliseconds. It is distinct from the edit and camera clocks.
* The [track markers](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/44236713c1db295a6ffc66189ae98dbdfd0cb9c4/docs/tutorials/otio-serialized-schema.md#L522-L541) use film frames. Green marks last one frame and identify named events. `photo` and `convoy` both start on frame 121. With `--captions`, blue markers preserve the exact caption text, line breaks, ranges, script IDs, claim IDs and overlapping clips. Card 5 starts over the photograph and runs into the convoy illustration. No gaps are filled. A caption marker gives an editorial interval. It cannot establish when a word was spoken.
* A [missing reference](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/44236713c1db295a6ffc66189ae98dbdfd0cb9c4/docs/tutorials/otio-serialized-schema.md#L543-L563) supplies no file location or verified extra frames for extending a trim. There is no sound, picture, subtitle track, render recipe or approval in this export. The JSON can still contain private script text, research notes, URLs and credit information. Review it before sharing and check every proposed reuse.

## Verify with the optional reader

The studio can perform an additional native readback when [OpenTimelineIO 0.18.1](https://pypi.org/project/OpenTimelineIO/0.18.1/) is available to the same Python interpreter. After setup, activate the studio environment and use [uv’s temporary dependency option](https://docs.astral.sh/uv/concepts/projects/run/#requesting-additional-dependencies). These commands require a compatible binary wheel. They leave the project dependencies and lockfile alone.

```sh
uv run --active --no-sync --no-build --with opentimelineio==0.18.1 \
  python -m studio.otio_out --episode habakkuk@breath --captions --verify \
  --out build/habakkuk/edits/breath/Verified.otio

uv run --active --no-sync --no-build --with opentimelineio==0.18.1 \
  python -m pytest -q tests/test_otio_out.py
```

The [exporter](../studio/otio_out.py) parses its JSON, serializes and parses again, and compares the complete decoded document. It checks the total duration and every clip placement, then [maps every film frame into camera time](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/44236713c1db295a6ffc66189ae98dbdfd0cb9c4/src/opentimelineio/item.cpp#L112-L159) against Pika’s selected source. A failed check or missing reader leaves no export. Only `--verify` imports the optional library.

### What passed

On 16 December 2026 UTC I tested CPython 3.12 on Linux x86-64 with the [official release](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/tree/44236713c1db295a6ffc66189ae98dbdfd0cb9c4) in an isolated temporary directory. I also tested the uv invocation offline with that wheel supplied by path. The [PyPI release record](https://pypi.org/pypi/OpenTimelineIO/0.18.1/json) identifies the tested wheel as `opentimelineio-0.18.1-cp312-cp312-manylinux2014_x86_64.manylinux_2_17_x86_64.whl`, SHA-256 `8f0924f818b496cf771612d489082bdb83f42b6bd97ed06589dd2e2c086742c9`.

| Edition | Frames at 24 fps | Clips | Events | Caption cards | Frames without captions | Active references |
|---|---:|---:|---:|---:|---:|---:|
| habakkuk@breath | 1,440 | 19 | 36 | 34 | 150 | 12 |
| habakkuk@feature | 1,393 | 19 | 36 | 33 | 97 | 12 |

In a separate file test I used the official [OTIO JSON adapter](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/44236713c1db295a6ffc66189ae98dbdfd0cb9c4/src/py-opentimelineio/opentimelineio/adapters/otio_json.py#L13-L40) with [media linking disabled](https://opentimelineio.readthedocs.io/en/v0.18.1/api/python/opentimelineio.media_linker.html). I wrote a renamed copy to another directory and reopened it. Both decoded documents matched in full after normalizing JSON key order and whitespace. Every position mapped from film to clip and back across all 2,833 frames.

With the optional reader present, the [tests](../tests/test_otio_out.py) repeat that file exchange and make two deliberate errors in separate copies. One changes only the `gap` source offset by one frame. The other claims an extra frame is available after `threshold` despite the missing media. The source check rejects both errors on both editions even though total duration and clip order stay unchanged. Without the reader the tests check that `--verify` stops and the ordinary export still works.

This verifies one metadata exchange with the official Python reader. Import into a nonlinear editor, preservation by an editor-specific adapter, relinking, playback, captions on screen and sound sync remain untested. Check any target editor on a disposable copy before relying on its markers or custom metadata. For a verified picture and sound handoff, use [the Blender timeline](TIMELINE.md).
