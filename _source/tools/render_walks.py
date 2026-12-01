"""Render the walking shots for the website: real camera moves through the café, from the same Blender
file and settings as the panoramas. Routes and camera per frame come from _source/walks.json.

Run on the Mac, from the elaichi-blender folder (Blender closed; the .blend is never saved):

    caffeinate -i /Applications/Blender.app/Contents/MacOS/Blender -b elaichi_cafe_v10.blend1 \
        --python ../elaichi-cafe-360/_source/tools/render_walks.py

  -- --preview      only quick small check frames (start, middle, end of every walk), about 2 minutes
  -- --only sit-t4  one walk

Frames go to ../elaichi-cafe-360/_source/walk-frames/<walk>/0001.jpg … A finished frame is skipped
when run again, so Ctrl+C is safe. The walks are rendered most-used first.
"""
import bpy, json, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.normpath(os.path.join(HERE, "..", ".."))
W = json.load(open(os.path.join(SITE, "_source", "walks.json")))
OUT = os.path.join(SITE, "_source", "walk-frames")
PREV = os.path.join(SITE, "_source", "walk-previews")

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
preview = "--preview" in argv
only = argv[argv.index("--only") + 1] if "--only" in argv else None

ORDER = ["entrance-tables", "tables-entrance", "tables-lamp", "lamp-tables", "lamp-counter", "counter-lamp",
         "sit-t4", "sit-t3", "sit-t5", "sit-t2", "sit-t6", "sit-t1", "sit-t7"]
names = [n for n in ORDER if n in W["clips"]] + [n for n in W["clips"] if n not in ORDER]
if only: names = [only]

scene = bpy.context.scene
scene.render.engine = "CYCLES"
try:                                                     # the Mac's graphics chip
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.refresh_devices() if hasattr(prefs, "refresh_devices") else prefs.get_devices()
    gpus = [d for d in prefs.devices if d.type == "METAL"]
    for d in prefs.devices: d.use = d.type == "METAL"
    scene.cycles.device = "GPU" if gpus else "CPU"
    print("Render device:", scene.cycles.device, [d.name for d in gpus])
except Exception as e:
    print("Could not switch to the GPU, rendering on the CPU:", e)

# a normal (not 360°) camera that walks the route; added only for this run
cd = bpy.data.cameras.new("Cam_Walk")
cd.type = "PERSP"; cd.sensor_fit = "AUTO"; cd.angle = math.radians(W["fov"]); cd.clip_start = 0.05
cam = bpy.data.objects.new("Cam_Walk", cd)
scene.collection.objects.link(cam)
scene.camera = cam
cam.rotation_mode = "XYZ"

full_samples = scene.cycles.samples
scene.render.fps = W["fps"]
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.color_mode = "RGB"

def place(f):
    x, y, z, yaw, pitch = f
    cam.location = (x, y, z)
    cam.rotation_euler = (math.radians(90 + pitch), 0.0, math.radians(-yaw))

def keyframes(frames):
    """keyframe the whole walk so Cycles can add natural motion blur between frames"""
    cam.animation_data_clear()
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"   # straight between frames
    for i, f in enumerate(frames, start=1):
        place(f)
        cam.keyframe_insert("location", frame=i)
        cam.keyframe_insert("rotation_euler", frame=i)
    scene.frame_start, scene.frame_end = 1, len(frames)

if preview:
    os.makedirs(PREV, exist_ok=True)
    scene.render.resolution_x = scene.render.resolution_y = 360
    scene.cycles.samples = 24
    scene.render.use_motion_blur = False
    scene.render.image_settings.quality = 82
    for n in names:
        fr = W["clips"][n]["frames"]
        keyframes(fr)
        for tag, i in (("a", 1), ("b", len(fr) // 2), ("c", len(fr))):
            scene.frame_set(i)
            scene.render.filepath = os.path.join(PREV, "%s-%s.jpg" % (n, tag))
            bpy.ops.render.render(write_still=True)
        print("Preview %s done" % n)
    print("PREVIEWS DONE")
    sys.exit(0)

scene.render.resolution_x = scene.render.resolution_y = W["size"]
scene.cycles.samples = max(64, min(full_samples, 96))    # motion hides a little noise; the denoiser does the rest
scene.render.use_persistent_data = True                  # keep the scene loaded between frames (much faster)
scene.render.use_motion_blur = True
scene.render.motion_blur_shutter = 0.5
scene.render.image_settings.quality = 92
print("Walk frames: %d px, %d samples (stills use %d)" % (W["size"], scene.cycles.samples, full_samples))

total = sum(len(W["clips"][n]["frames"]) for n in names)
done = 0; t_start = time.time(); rendered = 0
for n in names:
    fr = W["clips"][n]["frames"]
    folder = os.path.join(OUT, n); os.makedirs(folder, exist_ok=True)
    keyframes(fr)
    for i in range(1, len(fr) + 1):
        path = os.path.join(folder, "%04d.jpg" % i)
        done += 1
        if os.path.exists(path): continue
        scene.frame_set(i)
        scene.render.filepath = path
        bpy.ops.render.render(write_still=True)
        rendered += 1
        per = (time.time() - t_start) / rendered
        print("%s frame %d/%d | %.1f s a frame | about %.0f min left" % (n, i, len(fr), per, per * (total - done) / 60))
    open(os.path.join(folder, "DONE"), "w").write("%d frames\n" % len(fr))
    print("WALK DONE:", n)
print("ALL DONE")
