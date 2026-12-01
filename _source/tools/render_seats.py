"""Render the seven seated 360° views for the website, from the same Blender file as the other panoramas.

Run on the Mac, from the elaichi-blender folder (Blender stays closed; nothing in the .blend is saved):

    /Applications/Blender.app/Contents/MacOS/Blender -b elaichi_cafe_v10.blend1 \
        --python ../elaichi-cafe-360/_source/tools/render_seats.py

It first makes quick small previews of all seven seats (about a minute in total) in
../elaichi-cafe-360/_source/seat-previews/, then the full 4096 x 2048 renders, one by one, into
../elaichi-cafe-360/assets/pano/. A finished seat is skipped if you run it again, so you can stop
(Ctrl+C) and carry on later. Add  -- --only t3  to render one seat, or  -- --preview  for previews only.
"""
import bpy, json, math, os, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
SITE = os.path.normpath(os.path.join(HERE, "..", ".."))
SEATS = json.load(open(os.path.join(SITE, "_source", "seats.json")))["seats"]
OUT = os.path.join(SITE, "assets", "pano")
PREV = os.path.join(SITE, "_source", "seat-previews")
os.makedirs(PREV, exist_ok=True)

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
only = argv[argv.index("--only") + 1] if "--only" in argv else None
preview_only = "--preview" in argv
if only: SEATS = [s for s in SEATS if s["id"] == only]

scene = bpy.context.scene

# --- the panorama camera: the one the other four panoramas were rendered with
cam = bpy.data.objects.get("Cam_360_Centre")
if cam is None or cam.type != "CAMERA":
    cam = next((o for o in bpy.data.objects if o.type == "CAMERA" and getattr(o.data, "type", "") == "PANO"), None)
if cam is None:
    sys.exit("No panorama camera found (expected Cam_360_Centre).")
cam.data.type = "PANO"
if hasattr(cam.data, "panorama_type"):
    cam.data.panorama_type = "EQUIRECTANGULAR"
else:
    cam.data.cycles.panorama_type = "EQUIRECTANGULAR"
scene.camera = cam

# --- Cycles on the Mac's graphics chip
scene.render.engine = "CYCLES"
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.compute_device_type = "METAL"
    prefs.refresh_devices() if hasattr(prefs, "refresh_devices") else prefs.get_devices()
    gpus = [d for d in prefs.devices if d.type == "METAL"]
    for d in prefs.devices: d.use = d.type == "METAL"
    scene.cycles.device = "GPU" if gpus else "CPU"
    print("Render device:", scene.cycles.device, [d.name for d in gpus])
except Exception as e:
    print("Could not switch to the GPU, rendering on the CPU:", e)

full_samples = scene.cycles.samples
print("Samples in the file:", full_samples, "| denoise:", scene.cycles.use_denoising)

def shoot(seat, path, w, h, samples, fmt, quality=86):
    cam.location = seat["location"]
    cam.rotation_mode = "XYZ"
    cam.rotation_euler = [math.radians(a) for a in seat["rotation_euler_deg"]]
    scene.render.resolution_x, scene.render.resolution_y, scene.render.resolution_percentage = w, h, 100
    scene.cycles.samples = samples
    scene.render.image_settings.file_format = fmt
    if fmt == "JPEG":
        scene.render.image_settings.quality = quality
        scene.render.image_settings.color_mode = "RGB"
    scene.render.filepath = path
    t0 = time.time()
    bpy.ops.render.render(write_still=True)
    return time.time() - t0

# 1. quick previews, so the camera spots can be checked before the long renders
for s in SEATS:
    p = os.path.join(PREV, "preview-%s.jpg" % s["id"])
    secs = shoot(s, p, 1024, 512, 24, "JPEG", 80)
    print("Preview %s done in %.0f s -> %s" % (s["name"], secs, p))
if preview_only:
    sys.exit(0)

# 2. the real thing, same quality as the other panoramas
for i, s in enumerate(SEATS):
    p = os.path.join(OUT, s["file"])
    if os.path.exists(p) and not only:
        print("Skip %s (already rendered)" % s["name"]); continue
    print("Rendering %s (%d of %d)..." % (s["name"], i + 1, len(SEATS)))
    secs = shoot(s, p, 4096, 2048, full_samples, "JPEG", 86)
    print("%s done in %.1f min -> %s" % (s["name"], secs / 60, p))

print("ALL DONE")
