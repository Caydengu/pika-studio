"""Ask Cycles to evaluate the simulated meshes over the shutter interval."""


def sample(scene, shot):
    from ocean import sea_backend

    if sea_backend() != "swell":
        return
    common = ("Atlantic • spectral surface",)
    selected = {
        "threshold": (
            "Air | sea smoke",
            "Falling spray",
            "Wind | breaking spume",
            "Wind | crest flags",
            "Wind | ice run-up",
        ),
        "island": ("Mist | drifting fan", "Wall | cast white water", "Wind | jets and spindrift"),
    }
    for name in common + selected[shot]:
        obj = scene.objects[name]
        if obj.modifiers:
            raise ValueError("Check the deformation stack on " + name)
        # A callback mutating a mesh in place does not, by itself, tell
        # Cycles 4.2 to request the object's deformation samples.
        # Untextured displacement evaluates as constant one. Matching
        # its midpoint makes the displacement exactly zero. Nonzero
        # strength keeps the modifier active for the dependency graph.
        mod = obj.modifiers.new("Cycles | sample moving surface", "DISPLACE")
        mod.strength = 0.0001
        mod.mid_level = 1.0
        obj.update_tag()
