import bpy, json
from mathutils import Vector, Matrix

# ================= SETTINGS =================
JSON_PATH = r"path/to/outputs/motion_data.json"   # <- change to your own path
ARM_NAME = None       # None = first armature found, otherwise "ExactName"
FPS = 30              # Blender scene / render frame rate
MAX_FRAMES = None     # e.g. 150 to test quickly, None = whole video
SMOOTH = 2            # smoothing window (0 = none), 1-2 for fast movements
FLIP = False          # True if the character faces away from the camera

# Character bones (the end of the name is enough: "Hips" finds "mixamorig:Hips").
# For another character, change only the values on the right. None = ignore.
BONES = {
    "Hips": "Hips", "Spine": "Spine", "Spine1": "Spine1", "Spine2": "Spine2",
    "Neck": "Neck", "Head": "Head",
    "LeftArm": "LeftArm", "LeftForeArm": "LeftForeArm", "LeftHand": "LeftHand",
    "RightArm": "RightArm", "RightForeArm": "RightForeArm", "RightHand": "RightHand",
    "LeftUpLeg": "LeftUpLeg", "LeftLeg": "LeftLeg", "LeftFoot": "LeftFoot",
    "RightUpLeg": "RightUpLeg", "RightLeg": "RightLeg", "RightFoot": "RightFoot",
}
# ============================================

with open(JSON_PATH, "r", encoding="utf-8") as f:
    data = json.load(f)
if MAX_FRAMES:
    data = data[:MAX_FRAMES]

def conv(p):
    # MediaPipe (x right, y down, z toward camera) -> Blender (x right, y depth, z up)
    v = Vector((p["x"], p["z"], -p["y"]))
    return Vector((-v.x, -v.y, v.z)) if FLIP else v

frames = [{p["id"]: conv(p) for p in fd["landmarks"]} for fd in data]

def smooth(fr, k):
    if k == 0:
        return fr
    n, out = len(fr), []
    for i in range(n):
        lo, hi = max(0, i - k), min(n, i + k + 1)
        out.append({j: sum((fr[t][j] for t in range(lo, hi)), Vector()) / (hi - lo)
                    for j in fr[i]})
    return out

frames = smooth(frames, SMOOTH)

# Blender frame number computed from real time (handles gaps in the JSON)
numbers = [int(round(fd["timestamp_ms"] / 1000 * FPS)) + 1 for fd in data]

def segments(P):
    mid = lambda a, b: (P[a] + P[b]) / 2
    hip_c, sh_c, ear_c = mid(23, 24), mid(11, 12), mid(7, 8)
    s = {"Hips": (hip_c, sh_c), "Spine": (hip_c, sh_c), "Spine1": (hip_c, sh_c),
         "Spine2": (hip_c, sh_c), "Neck": (sh_c, ear_c), "Head": (sh_c, ear_c)}
    for side, sh, el, wr, idx, hp, kn, an, ft in (
        ("Left", 11, 13, 15, 19, 23, 25, 27, 31),
        ("Right", 12, 14, 16, 20, 24, 26, 28, 32),
    ):
        s[side + "Arm"] = (P[sh], P[el]);   s[side + "ForeArm"] = (P[el], P[wr])
        s[side + "Hand"] = (P[wr], P[idx])
        s[side + "UpLeg"] = (P[hp], P[kn]); s[side + "Leg"] = (P[kn], P[an])
        s[side + "Foot"] = (P[an], P[ft])
    return s

ORDER = ["Hips", "Spine", "Spine1", "Spine2", "Neck", "Head"]
for side in ("Left", "Right"):
    ORDER += [side + n for n in ("Arm", "ForeArm", "Hand", "UpLeg", "Leg", "Foot")]

# ---------- rig ----------
if bpy.context.object and bpy.context.object.mode != "OBJECT":
    bpy.ops.object.mode_set(mode="OBJECT")
rig = bpy.data.objects[ARM_NAME] if ARM_NAME else next(
    o for o in bpy.data.objects if o.type == "ARMATURE")
scene = bpy.context.scene
bpy.context.view_layer.objects.active = rig
print("Armature:", rig.name)

def find(suffix):
    for pb in rig.pose.bones:
        if pb.name == suffix or pb.name.endswith(":" + suffix) or pb.name.endswith(suffix):
            return pb
    return None

bones = {}
for key in ORDER:
    target = BONES.get(key)
    pb = find(target) if target else None
    if pb:
        bones[key] = pb
    else:
        print("Bone ignored (not found):", key)
ORDER = [n for n in ORDER if n in bones]
for need in ("Hips", "LeftUpLeg", "RightUpLeg", "LeftArm", "RightArm"):
    if need not in bones:
        raise Exception("Required bone missing: " + need)

chest = next(n for n in ("Spine2", "Spine1", "Spine") if n in bones)

inv = rig.matrix_world.to_3x3().inverted()
to_arm = lambda d: (inv @ d).normalized()
update = bpy.context.view_layer.update

def reset_pose():
    for pb in rig.pose.bones:
        pb.rotation_mode = "QUATERNION"
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
        pb.scale = (1, 1, 1)
    update()

def aim(pb, d):
    """Rotate the bone so its Y axis points along d (armature space)."""
    cur = (pb.tail - pb.head).normalized()
    q = cur.rotation_difference(d)
    m = pb.matrix
    pb.matrix = Matrix.Translation(m.translation) @ (q.to_matrix() @ m.to_3x3()).to_4x4()
    update()

def twist(pb, current_line, target_line):
    """Rotate the bone around its own axis to align a line (hips or shoulders)."""
    axis = (pb.tail - pb.head).normalized()
    proj = lambda v: (v - v.dot(axis) * axis).normalized()
    a, b = proj(current_line), proj(target_line)
    ang = a.angle(b)
    if a.cross(b).dot(axis) < 0:
        ang = -ang
    m = pb.matrix
    pb.matrix = Matrix.Translation(m.translation) @ (Matrix.Rotation(ang, 3, axis) @ m.to_3x3()).to_4x4()
    update()

# ---------- animation ----------
rig.animation_data_clear()
prev = {}

for i, P in enumerate(frames):
    f = numbers[i]
    scene.frame_set(f)
    reset_pose()
    segs = segments(P)

    for name in ORDER:
        a, b = segs[name]
        aim(bones[name], to_arm(b - a))
        if name == "Hips":
            twist(bones["Hips"],
                  bones["LeftUpLeg"].head - bones["RightUpLeg"].head,
                  to_arm(P[23] - P[24]))
        if name == chest:
            twist(bones[chest],
                  bones["LeftArm"].head - bones["RightArm"].head,
                  to_arm(P[11] - P[12]))

    for name in ORDER:
        pb = bones[name]
        q = pb.rotation_quaternion.copy()
        if name in prev and q.dot(prev[name]) < 0:
            q.negate()                      # avoid sign flips
        pb.rotation_quaternion = q
        prev[name] = q
        pb.keyframe_insert("rotation_quaternion", frame=f, group=name)

    if i % 25 == 0:
        print("Entry %d / %d (Blender frame %d)" % (i + 1, len(frames), f))

scene.render.fps = FPS
scene.render.fps_base = 1.0
scene.frame_start, scene.frame_end = 1, numbers[-1]
scene.frame_set(1)
print("Done: %d entries, frame 1 -> %d (%.2f s)" % (
    len(frames), numbers[-1], numbers[-1] / FPS))