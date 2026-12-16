"""A single alternate angle in an otherwise unchanged recording. Runs only in Blender."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import angle_camera as camera


def reframe(scene, job):
    row = job["angle"]
    original = next(a for a in job["plan"]["angles"] if a["id"] == row["id"])
    cam = scene.objects[camera._angle(original)]
    for n in (1, scene.frame_end):
        scene.frame_set(n)
        camera.check_camera(scene, original, n)
    camera.rig(scene, cam, row)
    # The render loop also verifies pose, focus and lens at each chosen frame.
    for n in (1, scene.frame_end):
        scene.frame_set(n)
        camera.check_camera(scene, row, n)
    return scene


def main():
    # Run the exact loader and renderer used for the base pictures, inserting
    # only an in-memory lens change after the saved recording is checked.
    saved = camera.ready

    def ready(job):
        if job["mode"] != "render":
            raise ValueError("Only a render may substitute a camera")
        return reframe(saved(job), job)

    try:
        camera.ready = ready
        camera.main()
    finally:
        camera.ready = saved


if __name__ == "__main__":
    main()
