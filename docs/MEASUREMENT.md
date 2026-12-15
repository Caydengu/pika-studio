# Track a length in the original camera

A length needs two physical endpoints, a little time to read and one number. Let the spoken caption carry that number. A line with square terminal marks can show which distance was meant.

## Declare the anchors

The shot can carry `locators` in Blender world coordinates. The studio assumes one metre per Blender unit for a measurement. Here the endpoints line up with a nominal 600 m span. Both are offset to the side so the line does not hide the runway. Ship and runway lengths have different historical sources.

```json
{
  "locators": {
    "aft": [-75, -300, 15.8],
    "fore": [-75, 300, 15.8]
  }
}
```

Choose on, hold and exclusive exit in the episode's master clock. This example assumes the chosen shot covers frames 640 through 709. You can also substitute the names of existing events for those integers.

```json
{
  "measurements": [
    {
      "shot": "long", "a": "aft", "b": "fore", "metres": 600,
      "start": 640, "full": 660, "end": 710
    }
  ]
}
```

The endpoints are fixed in the scene. The outline is a graphic placed on top, so the editor must watch where objects pass in front. The renderer evaluates the live camera at the centre of every shutter and writes normalized image position, camera depth and a SHA-256 of the matching PNG alongside each measured frame. The studio checks the length of the world segment, the frame identity, the camera projection, the reserved space for platform controls, motion between frames and the actual caption ink. A damaged projection triggers a fresh render of the affected frame. Changing only the timing of the graphic leaves the camera images reusable.

## Make the call at phone size

Use `cut --shots long` for the measured version, `cut --shots long --no-graphics` for captions alone and `cut --shots long --clean` for a plate with no added type or graphics. Give them separate output names. Resize the encoded result to phone scale. Ask which distance is being measured before discussing color or style. If the line suggests the wrong object, reframe it or leave it out.

Default delivery stays at the project dimensions when the render scale exceeds 100%. For a double-resolution delivery, render at `--scale 200`, use `cut --scale 200 --native` and check it with `verify FILE --uhd`. This is separate from verifying the 100% master.
