"""What every render of the museum shares: its options, the camera, the
renderer's quality and the file it writes."""

import os
import sys

import bpy
from mathutils import Vector
from shapes import aim


def add_arguments(parser, width=1280, samples=64):
    parser.add_argument("--out", required=True)
    parser.add_argument("--width", type=int, default=width)
    parser.add_argument("--samples", type=int, default=samples)
    parser.add_argument("--noise", type=float, default=0.03, help="when a pixel is good enough")
    parser.add_argument(
        "--crop",
        type=float,
        nargs=4,
        metavar=("LEFT", "TOP", "RIGHT", "BOTTOM"),
        help="only this part of the picture, from 0 to 1",
    )
    parser.add_argument("--device", choices=("CPU", "HIP"), default="CPU")
    parser.add_argument("--save", help="the scene, as a .blend, to look into it")


def new_scene(args):
    """An empty one, on the device asked for."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    if args.device == "CPU":
        scene.cycles.device = "CPU"
        return
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = args.device
    prefs.get_devices()
    cards = [device for device in prefs.devices if device.type == args.device]
    if not cards:
        sys.exit(
            f"Blender finds no {args.device} device here: without --device it uses the processor."
        )
    for device in prefs.devices:
        device.use = device.type == args.device
    print("Rendering on", ", ".join(card.name for card in cards))
    scene.cycles.device = "GPU"


def camera(at, target, lens, focus, stop):
    data = bpy.data.cameras.new("camera")
    data.lens, data.sensor_width, data.clip_start = lens, 36.0, 0.01
    data.dof.use_dof, data.dof.aperture_fstop = True, stop
    data.dof.aperture_blades = 7
    data.dof.focus_distance = (Vector(focus) - Vector(at)).length
    obj = bpy.data.objects.new("camera", data)
    obj.location = at
    bpy.context.collection.objects.link(obj)
    aim(obj, target)
    bpy.context.scene.camera = obj


def render(args, exposure, square=False):
    scene = bpy.context.scene
    cycles = scene.cycles
    cycles.samples, cycles.use_adaptive_sampling = args.samples, True
    cycles.adaptive_threshold = args.noise
    cycles.use_denoising, cycles.denoiser = True, "OPENIMAGEDENOISE"
    cycles.max_bounces, cycles.diffuse_bounces, cycles.glossy_bounces = 10, 3, 4
    cycles.transparent_max_bounces, cycles.volume_bounces = 40, 0
    cycles.caustics_reflective = cycles.caustics_refractive = False
    cycles.sample_clamp_indirect = 4.0
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.exposure = exposure
    out = scene.render
    out.resolution_x = args.width
    out.resolution_y = args.width if square else args.width * 9 // 16
    if args.crop:
        left, top, right, bottom = args.crop
        out.use_border = out.use_crop_to_border = True
        out.border_min_x, out.border_max_x = left, right
        out.border_min_y, out.border_max_y = 1 - bottom, 1 - top
    out.image_settings.file_format, out.image_settings.color_mode = "PNG", "RGB"
    # Nothing of this computer goes in the picture's metadata.
    for field in dir(out):
        if field.startswith("use_stamp"):
            setattr(out, field, False)
    out.filepath = os.path.abspath(args.out)
    if args.save:
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(args.save))
    bpy.ops.render.render(write_still=True)
