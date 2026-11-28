"""Armature, encaixes e poses de inspeção da versão Premium."""

from math import radians, sqrt

import bpy
from mathutils import Euler, Matrix, Vector


ARMATURE_NAME = "SrCifrao_Rig"
IK_NAME = "IK · 2 ossos"

# Eixos em repouso: Z para cima, -Y para frente e +X para a esquerda do personagem.
SOCKETS = {
    "Socket_Cane": ("hand.R", (-0.252, -0.105, 0.525)),
    "Socket_Wallet": ("hand.L", (0.252, -0.105, 0.525)),
    "Socket_Coin": ("hand.R", (-0.252, -0.139, 0.530)),
    "Socket_Banknote": ("hand.R", (-0.252, -0.139, 0.530)),
}

FACE_POSES = {
    "neutral": {},
    "happy": {"smile": 0.95, "blink_L": 0.19, "blink_R": 0.19, "brow_up": 0.17},
    "thinking": {"blink_L": 0.18, "blink_R": 0.32, "brow_down": 0.62, "viseme_B": 0.35},
    "surprise": {"brow_up": 1.0, "viseme_D": 0.90},
    "worried": {"brow_down": 1.0, "blink_L": 0.2, "blink_R": 0.14, "viseme_C": 0.38},
    "proud": {"smile": 0.60, "blink_L": 0.35, "blink_R": 0.30, "brow_up": 0.26},
    "listening": {"brow_up": 0.45, "blink_L": 0.15, "blink_R": 0.04, "smile": 0.11},
    "explaining": {"brow_up": 0.32, "viseme_A": 0.60, "smile": 0.27},
    "speaking": {"viseme_E": 0.72, "brow_up": 0.23},
    "greeting": {"smile": 0.85, "brow_up": 0.35},
    "wallet": {"blink_L": 0.12, "blink_R": 0.12, "smile": 0.10},
    "coin": {"smile": 0.68, "brow_up": 0.30},
    "cane": {"smile": 0.54, "blink_L": 0.03, "blink_R": 0.03, "brow_up": 0.14},
    "walk": {"smile": 0.15},
    "dollar": {"smile": 0.51, "brow_up": 0.45},
}

# Rotações incrementais nos eixos de repouso do modelo, em graus.
BODY_TURNS = {
    "happy": {"head": (-7, -7, -2)},
    "thinking": {"head": (5, 10, -8), "eye.L": (-6, 0, -14), "eye.R": (-6, 0, -14)},
    "surprise": {"head": (-8, 0, -2)},
    "worried": {"head": (7, -6, 4)},
    "proud": {"head": (-11, 7, 8)},
    "listening": {"head": (1, -13, 8)},
    "explaining": {"head": (-2, 3, 3)},
    "speaking": {"head": (-3, 0, -4)},
    "greeting": {"head": (-3, -5, -5)},
    "wallet": {"head": (15, 1, -1), "eye.L": (10, 0, 0), "eye.R": (10, 0, 0)},
    "coin": {"head": (3, -4, -13), "eye.L": (4, 0, -12), "eye.R": (4, 0, -12)},
    "cane": {"chest": (-3, -5, 3), "neck": (-1, -1, 0), "head": (-4, -3, 1)},
    "walk": {"chest": (-1, 0, -7), "head": (1, -1, 5)},
    "dollar": {"head": (-2, -4, -13), "eye.L": (0, 0, -14), "eye.R": (0, 0, -14)},
}

# Pontos de pulso em metros, direção preferida do cotovelo e orientação final
# da mão relativa ao repouso. O solver curto grava a pose em FK.
HAND_PLACEMENTS = {
    "thinking": {"L": ((0.156, -0.177, 1.002), (1, 0, -1), (0, 77, -8))},
    "explaining": {"L": ((0.320, -0.182, 0.787), (1, 0.3, -1), (-35, -26, 0))},
    "speaking": {"L": ((0.279, -0.184, 0.754), (1, 0.3, -1), (-28, -20, 0))},
    "greeting": {"L": ((0.344, -0.119, 0.980), (1, 0.3, -1), (-157, -8, 3))},
    "wallet": {
        "L": ((0.080, -0.216, 0.729), (1, 0.15, -0.6), (0, 0, 0)),
        "R": ((-0.006, -0.196, 0.773), (-1, 0.15, -0.6), (0, 0, -9)),
    },
    "coin": {"R": ((-0.289, -0.197, 0.824), (-1, 0.25, -1), (0, 0, 0))},
    "cane": {
        "L": ((0.128, -0.162, 0.790), (1, 0.2, -1), (-120, -25, -20)),
        "R": ((-0.315, -0.114, 0.570), (-1, 0.3, -1), (0, -3, -8)),
    },
    "walk": {
        "L": ((0.239, -0.149, 0.631), (1, 0.2, -1), (-10, -5, 0)),
        "R": ((-0.248, 0.044, 0.571), (-1, 0.1, -1), (9, 4, 0)),
    },
    "dollar": {"R": ((-0.405, -0.120, 0.943), (-0.3, 0.2, -1), (0, 62, -12))},
}

GRIP_POSES = {
    "neutral": {"R": 0.8},
    "thinking": {"L": 0.35},
    "speaking": {"R": 0.8},
    "greeting": {"L": 0.06, "R": 0.8},
    "wallet": {"L": 0.52, "R": 0.32},
    "coin": {"R": 0.44},
    "cane": {"L": 0.82, "R": 0.79},
    "walk": {"R": 0.8},
    "dollar": {"R": 0.08},
}


def _add_bone(bones, name, head, tail, parent=None, deform=True):
    bone = bones.new(name)
    bone.head, bone.tail = head, tail
    if parent:
        bone.parent = bones[parent]
    bone.use_deform = deform
    return bone


def _add_skeleton(bones):
    trunk = (
        ("root", (0, 0, 0), (0, 0, 0.21), None),
        ("pelvis", (0, 0.03, 0.55), (0, 0.02, 0.65), "root"),
        ("spine", (0, 0.02, 0.65), (0, 0.012, 0.78), "pelvis"),
        ("chest", (0, 0.012, 0.78), (0, 0, 0.9), "spine"),
        ("neck", (0, 0, 0.9), (0, -0.006, 1.025), "chest"),
        ("head", (0, -0.006, 1.025), (0, -0.006, 1.3), "neck"),
        ("jaw", (0, -0.101, 1.087), (0, -0.228, 1.06), "head"),
    )
    for name, head, tail, parent in trunk:
        _add_bone(bones, name, head, tail, parent)

    for side, sign in (("L", 1), ("R", -1)):
        shoulder, elbow, wrist = (
            (sign * 0.177, 0.015, 0.875),
            (sign * 0.240, -0.016, 0.700),
            (sign * 0.252, -0.084, 0.569),
        )
        palm = (sign * 0.252, -0.105, 0.525)
        hip, knee, ankle = (
            (sign * 0.090, 0.035, 0.545),
            (sign * 0.104, 0.020, 0.263),
            (sign * 0.108, 0.025, 0.112),
        )
        toes = (sign * 0.113, -0.105, 0.045)
        eye = (sign * 0.052, -0.105, 1.176)

        _add_bone(bones, f"eye.{side}", eye, (eye[0], eye[1] - 0.047, eye[2]), "head")
        _add_bone(bones, f"upper_arm.{side}", shoulder, elbow, "chest")
        _add_bone(bones, f"forearm.{side}", elbow, wrist, f"upper_arm.{side}")
        _add_bone(bones, f"hand.{side}", wrist, palm, f"forearm.{side}")
        _add_bone(bones, f"thigh.{side}", hip, knee, "pelvis")
        _add_bone(bones, f"shin.{side}", knee, ankle, f"thigh.{side}")
        _add_bone(bones, f"foot.{side}", ankle, toes, f"shin.{side}")

        for control, pole, start, joint, end in (
            ("Hand", "Elbow", shoulder, elbow, wrist),
            ("Foot", "Knee", hip, knee, ankle),
        ):
            origin, hinge, end = Vector(start), Vector(joint), Vector(end)
            direction = (end - origin).normalized()
            outward = (hinge - origin) - (hinge - origin).dot(direction) * direction
            pole_position = hinge + 0.20 * outward.normalized()
            _add_bone(
                bones, f"IK_{control}.{side}", end, end + Vector((0, -0.09, 0)), "root", False
            )
            _add_bone(
                bones, f"Pole_{pole}.{side}", pole_position,
                pole_position + Vector((0, 0, 0.045)), "root", False
            )


def _add_ik(rig, near_joint, hinge_joint, target, pole):
    hinge = rig.pose.bones[hinge_joint]
    root_bone = rig.data.bones[near_joint]
    pole_bone = rig.data.bones[pole]
    end_bone = hinge.bone
    direction = root_bone.tail_local - root_bone.head_local
    normal = (end_bone.tail_local - root_bone.head_local).cross(
        pole_bone.head_local - root_bone.head_local
    )
    projected = normal.cross(direction).normalized()
    x_axis = root_bone.matrix_local.to_3x3().col[0].normalized()
    angle = x_axis.angle(projected)
    if x_axis.cross(projected).dot(direction) < 0:
        angle = -angle

    constraint = hinge.constraints.new("IK")
    constraint.name = IK_NAME
    constraint.target = rig
    constraint.subtarget = target
    constraint.pole_target = rig
    constraint.pole_subtarget = pole
    # Blender applies the pole offset in the opposite direction from the angle measured above.
    constraint.pole_angle = -angle
    constraint.chain_count = 2
    constraint.use_stretch = False
    constraint.use_rotation = False
    constraint.influence = 0.0


def _setup_controls(rig):
    deformation = rig.data.collections.new("Deformação · FK")
    controls = rig.data.collections.new("Controles · IK")
    for bone in rig.data.bones:
        target_collection = deformation if bone.use_deform else controls
        target_collection.assign(bone)
        if not bone.use_deform:
            bone.color.palette = "THEME04" if bone.name.startswith("IK_") else "THEME03"
    rig.data.collections.active = deformation

    for side in ("L", "R"):
        _add_ik(rig, f"upper_arm.{side}", f"forearm.{side}", f"IK_Hand.{side}", f"Pole_Elbow.{side}")
        _add_ik(rig, f"thigh.{side}", f"shin.{side}", f"IK_Foot.{side}", f"Pole_Knee.{side}")


def _bind_geometry(rig):
    deform_names = {bone.name for bone in rig.data.bones if bone.use_deform}
    layer = bpy.context.view_layer
    candidates = tuple(layer.objects)
    for obj in candidates:
        bone_name = obj.get("sr_bone")
        groups = {group.index: group.name for group in obj.vertex_groups if group.name in deform_names}
        if bone_name is None and not groups:
            continue
        if bone_name is not None and bone_name not in deform_names:
            raise ValueError(f"Osso de deformação desconhecido em {obj.name}: {bone_name}")

        world_transform = obj.matrix_world.copy()
        if obj.type == "CURVE":
            bpy.ops.object.select_all(action="DESELECT")
            layer.objects.active = obj
            obj.select_set(True)
            bpy.ops.object.convert(target="MESH")
            obj = layer.objects.active
        if obj.type != "MESH":
            raise TypeError(f"Geometria do rig deve ser malha ou curva: {obj.name}")

        if not groups:
            group = obj.vertex_groups.new(name=bone_name)
            group.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
        else:
            for vertex in obj.data.vertices:
                total = sum(group.weight for group in vertex.groups if group.group in groups)
                if abs(total - 1) > 0.0001:
                    raise ValueError(f"Pesos inválidos em {obj.name}, vértice {vertex.index}: {total}")

        obj.parent = rig
        obj.parent_type = "OBJECT"
        obj.matrix_parent_inverse = Matrix.Identity(4)
        obj.matrix_world = world_transform
        modifier = obj.modifiers.new("Deformação do Sr. Cifrão", "ARMATURE")
        modifier.object = rig
        modifier.use_vertex_groups = True


def _add_sockets(rig, collection):
    for name, (bone, position) in SOCKETS.items():
        socket = bpy.data.objects.new(name, None)
        collection.objects.link(socket)
        socket.empty_display_type = "PLAIN_AXES"
        socket.empty_display_size = 0.046
        socket.parent = rig
        socket.parent_type = "BONE"
        socket.parent_bone = bone
        bpy.context.view_layer.update()
        socket.matrix_world = Matrix.Translation(position)


def build_rig(root):
    """Vincula as malhas preparadas ao esqueleto e cria os quatro encaixes."""
    if root is None or not root.users_collection:
        raise ValueError("A raiz AvatarRoot deve estar ligada à cena.")
    layer = bpy.context.view_layer
    collection = root.users_collection[0]
    armature = bpy.data.armatures.new(ARMATURE_NAME)
    rig = bpy.data.objects.new(ARMATURE_NAME, armature)
    collection.objects.link(rig)
    rig.parent = root
    rig.show_in_front = True
    armature.display_type = "OCTAHEDRAL"
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    layer.objects.active = rig

    bpy.ops.object.mode_set(mode="EDIT")
    _add_skeleton(armature.edit_bones)
    bpy.ops.object.mode_set(mode="OBJECT")
    _setup_controls(rig)
    layer.update()

    _bind_geometry(rig)
    _add_sockets(rig, collection)
    bpy.ops.object.select_all(action="DESELECT")
    rig.select_set(True)
    layer.objects.active = rig
    layer.update()
    return rig


def _rotation(degrees):
    return Euler(tuple(radians(value) for value in degrees), "XYZ").to_quaternion()


def _turn(bone, degrees):
    rest_rotation = bone.bone.matrix_local.to_quaternion()
    bone.rotation_quaternion = rest_rotation.inverted() @ _rotation(degrees) @ rest_rotation


def _aim(bone, direction):
    facing = (bone.tail - bone.head).normalized()
    transform = facing.rotation_difference(direction.normalized()).to_matrix().to_4x4() @ bone.matrix
    transform.translation = bone.head
    bone.matrix = transform
    bpy.context.view_layer.update()


def _place_limb(rig, names, target, bend, end_turn):
    upper, lower, end = (rig.pose.bones[name] for name in names)
    origin = upper.head.copy()
    reach = Vector(target) - origin
    direction = reach.normalized()
    length_a, length_b = upper.bone.length, lower.bone.length
    distance = min(max(reach.length, abs(length_a - length_b) + 0.0001), length_a + length_b - 0.0001)
    bone_projection = (length_a**2 + distance**2 - length_b**2) / (2 * distance)
    bone_offset = sqrt(max(length_a**2 - bone_projection**2, 0))
    guide = Vector(bend)
    in_plane = (guide - direction.dot(guide) * direction).normalized()
    hinge = origin + direction * bone_projection + in_plane * bone_offset
    wrist_or_ankle = origin + direction * distance

    _aim(upper, hinge - upper.head)
    _aim(lower, wrist_or_ankle - lower.head)
    rotation = _rotation(end_turn) @ end.bone.matrix_local.to_quaternion()
    transform = rotation.to_matrix().to_4x4()
    transform.translation = end.head
    end.matrix = transform
    bpy.context.view_layer.update()


def _pose_face_and_grip(rig, name):
    weights = FACE_POSES[name]
    grip = GRIP_POSES.get(name, {})
    for obj in rig.children:
        if obj.type != "MESH" or not obj.data.shape_keys:
            continue
        bone_name = obj.get("sr_bone", "")
        for key in obj.data.shape_keys.key_blocks[1:]:
            if key.name == "grip" and bone_name.startswith("hand."):
                key.value = grip.get(bone_name[-1], 0.0)
            else:
                key.value = weights.get(key.name, 0.0)


def apply_pose(rig, name):
    """Aplica uma pose estática reproduzível, a partir do repouso."""
    if name not in FACE_POSES:
        raise ValueError(f"Pose desconhecida: {name}")

    for bone in rig.pose.bones:
        bone.rotation_mode = "QUATERNION"
        bone.matrix_basis = Matrix.Identity(4)
        constraint = bone.constraints.get(IK_NAME)
        if constraint:
            constraint.influence = 0.0

    for bone, degrees in BODY_TURNS.get(name, {}).items():
        _turn(rig.pose.bones[bone], degrees)
    bpy.context.view_layer.update()

    for side, (position, guide, end_turn) in HAND_PLACEMENTS.get(name, {}).items():
        names = (f"upper_arm.{side}", f"forearm.{side}", f"hand.{side}")
        _place_limb(rig, names, position, guide, end_turn)

    stance = {
        "cane": (
            ("L", (0.128, -0.024, 0.112), (0, 0, 9)),
            ("R", (-0.123, 0.053, 0.112), (0, 0, -8)),
        ),
        "walk": (
            ("L", (0.104, -0.103, 0.154), (-14, 0, 0)),
            ("R", (-0.112, 0.105, 0.1624), (21, 0, 0)),
        ),
    }.get(name, ())
    for side, position, angle in stance:
        _place_limb(
            rig, (f"thigh.{side}", f"shin.{side}", f"foot.{side}"),
            position, (0, -1, 0), angle,
        )

    _pose_face_and_grip(rig, name)
    bpy.context.view_layer.update()
