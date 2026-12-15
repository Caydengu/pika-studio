"""For wet_deck.embellish scenes. Run once per fresh copy before rendering."""

import bpy
from mathutils import Vector


def refine(scene):
    tire = scene.objects["Pressed sidewall"]
    water = scene.objects["Rainwater"]
    sky = scene.objects["Sky return"]
    sun = scene.objects["Break in the cloud"]
    rubber = sky.light_linking.receiver_collection
    if not rubber or list(rubber.objects) != [tire] or sun.light_linking.receiver_collection:
        raise ValueError("Expected the original wet deck light links")

    def copy_light(source, name, receivers, watts):
        ob = source.copy()
        ob.data = source.data.copy()
        ob.name = ob.data.name = name
        ob.data.energy = watts
        ob.light_linking.receiver_collection = receivers
        scene.collection.objects.link(ob)
        return ob

    # Split out the direct sun on just the puddle. Preserve the source
    # direction, angular size and colour, including the original rim on rubber.
    exclude = bpy.data.collections.new("Rain | bypass puddle")
    exclude.objects.link(water)
    exclude.collection_objects[0].light_linking.link_state = "EXCLUDE"
    sun.light_linking.receiver_collection = exclude
    pool = bpy.data.collections.new("Rain | puddle only")
    pool.objects.link(water)
    copy_light(sun, "Rain | filtered sun", pool, 0.12 * sun.data.energy)

    def bounce(name, receivers, power, width, height, position, target):
        ob = copy_light(sky, name, receivers, power)
        ob.data.color = (0.72, 0.83, 1.0)
        ob.data.size, ob.data.size_y = width, height
        ob.location = tire.location + Vector(position)
        aim = tire.location + Vector(target) - ob.location
        ob.rotation_euler = aim.to_track_quat("-Z", "Y").to_euler()

    # Graze the shoulder. A separate soft return lifts the reflected tread
    # without reaching through the wheel into the contact shadow.
    bounce("Rain | apron return", rubber, 2.3, 1.1, 0.24, (0.88, -0.68, 0.13), (0.12, -0.15, 0.06))
    bounce("Rain | overcast", pool, 7, 0.74, 0.7, (0.01, -0.7, 0.65), (0.13, -0.37, 0))
