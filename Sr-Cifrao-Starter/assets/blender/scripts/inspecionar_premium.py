"""Reabre o mestre P1, verifica o rig e inspeciona um GLB estrutural."""

import argparse
import json
import math
import struct
import sys
from collections import defaultdict
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
sys.dont_write_bytecode = True

from premium_rig import apply_pose


def manifest():
    path = SCRIPT_DIR.parents[2] / "contracts" / "animation-manifest.json"
    return json.loads(path.read_text(encoding="utf-8"))


def inspect_meshes(meshes, rig):
    graph = bpy.context.evaluated_depsgraph_get()
    counts = defaultdict(int)
    shape_motion = defaultdict(float)
    min_xyz, max_xyz = [math.inf] * 3, [-math.inf] * 3
    deform_names = {bone.name for bone in rig.data.bones if bone.use_deform}
    for obj in meshes:
        skinned = any(mod.type == "ARMATURE" and mod.object == rig for mod in obj.modifiers)
        if skinned:
            groups = {group.index for group in obj.vertex_groups if group.name in deform_names}
            counts["skinned_meshes"] += 1
            for vertex in obj.data.vertices:
                weights = [part.weight for part in vertex.groups if part.group in groups]
                assert abs(sum(weights) - 1) < 0.0001, f"{obj.name}: soma de pesos"
                assert len(weights) <= 4, f"{obj.name}: influências demais no vértice {vertex.index}"
                counts["weighted_vertices"] += 1

        evaluated = obj.evaluated_get(graph)
        data = evaluated.to_mesh()
        try:
            data.calc_loop_triangles()
            counts["triangles"] += len(data.loop_triangles)
            if skinned:
                counts["skinned_triangles"] += len(data.loop_triangles)
            for vertex in data.vertices:
                coordinate = evaluated.matrix_world @ vertex.co
                assert all(math.isfinite(value) for value in coordinate), obj.name
                if skinned:
                    for axis in range(3):
                        min_xyz[axis] = min(min_xyz[axis], coordinate[axis])
                        max_xyz[axis] = max(max_xyz[axis], coordinate[axis])
        finally:
            evaluated.to_mesh_clear()

        if obj.data.shape_keys:
            keys = obj.data.shape_keys
            for key in keys.key_blocks:
                if key == keys.reference_key:
                    continue
                offset = max(
                    (vertex.co - base.co).length
                    for vertex, base in zip(key.data, keys.reference_key.data)
                )
                shape_motion[key.name] = max(shape_motion[key.name], offset)
    counts["mesh_objects"] = len(meshes)
    return dict(counts), dict(shape_motion), [round(b - a, 4) for a, b in zip(min_xyz, max_xyz)]


def test_pose(rig):
    socket = bpy.data.objects["Socket_Cane"]
    hand = bpy.data.objects["Socket_Wallet"]
    dollar = bpy.data.objects["DollarSign"]
    apply_pose(rig, "neutral")
    bpy.context.view_layer.update()
    before = hand.matrix_world.translation.copy()
    dollar_before = dollar.matrix_world.copy()
    apply_pose(rig, "greeting")
    bpy.context.view_layer.update()
    displacement = (hand.matrix_world.translation - before).length
    assert displacement > 0.08, "A saudação deve levantar a mão livre"
    assert dollar.matrix_world == dollar_before, "O cifrão deve ser independente da pose"
    apply_pose(rig, "neutral")
    bpy.context.view_layer.update()
    assert (hand.matrix_world.translation - before).length < 1e-5, "O preset neutro deve restaurar a mão"
    assert socket.parent == rig and socket.parent_bone == "hand.R"

    control = rig.pose.bones["IK_Hand.L"]
    chain = rig.pose.bones["forearm.L"]
    constraint = next(item for item in chain.constraints if item.type == "IK")
    matrix_before = control.matrix.copy()
    target = control.matrix.copy()
    target.translation += Vector((0.005, -0.050, 0.045))
    control.matrix = target
    constraint.influence = 1
    bpy.context.view_layer.update()
    error = (chain.tail - control.head).length
    assert error < 0.005, f"O IK do punho desviou {error} m"
    constraint.influence = 0
    control.matrix = matrix_before
    apply_pose(rig, "neutral")
    bpy.context.view_layer.update()
    return {"greeting_hand_displacement_m": round(displacement, 4), "left_wrist_ik_error_m": round(error, 6)}


def verify_glb(path, spec):
    bpy.ops.export_scene.gltf(
        filepath=str(path),
        collection="Avatar",
        export_format="GLB",
        export_animations=False,
        export_cameras=False,
        export_lights=False,
        export_skins=True,
        export_morph=True,
        export_morph_normal=True,
    )
    with path.open("rb") as stream:
        magic, version, length = struct.unpack("<4sII", stream.read(12))
        chunk_length, chunk_type = struct.unpack("<I4s", stream.read(8))
        assert (magic, version, length, chunk_type) == (b"glTF", 2, path.stat().st_size, b"JSON")
        scene = json.loads(stream.read(chunk_length))
    properties = {node.get("name") for node in scene["nodes"]}
    exported_morphs = {name for mesh in scene["meshes"] for name in mesh.get("extras", {}).get("targetNames", [])}
    assert set(spec["nodes"]) <= properties, set(spec["nodes"]) - properties
    assert set(spec["morphTargets"]) <= exported_morphs, set(spec["morphTargets"]) - exported_morphs
    assert scene.get("skins"), "A exportação precisa conter skin"
    assert not scene.get("animations"), "Esta prova é estática"
    accessors = scene["accessors"]
    triangles = sum(
        accessors[primitive["indices"]]["count"] // 3
        for mesh in scene["meshes"]
        for primitive in mesh["primitives"]
        if primitive.get("mode", 4) == 4 and "indices" in primitive
    )
    materials = {
        name: sum(len(mesh["primitives"]) for mesh in scene["meshes"])
        if name == "primitives" else len(scene.get(name, []))
        for name in ("materials", "primitives", "images")
    }
    return {
        "bytes": path.stat().st_size,
        "triangles": triangles,
        "skins": len(scene["skins"]),
        "animations": len(scene.get("animations", [])),
        "contract_nodes": spec["nodes"],
        "contract_morphs": spec["morphTargets"],
        **materials,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--destino", type=Path, required=True)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:])
    staging = args.destino.resolve()
    spec = manifest()
    character = bpy.data.collections["Avatar"]
    rig, = [obj for obj in character.all_objects if obj.type == "ARMATURE"]
    meshes = [obj for obj in character.all_objects if obj.type == "MESH"]
    nodes = {obj.name for obj in character.all_objects}
    assert set(spec["nodes"]) <= nodes
    assert bpy.data.objects["DollarSign"].parent.name == "AvatarRoot"
    assert bpy.data.objects["WalletHinge"].parent.name == "Wallet"
    assert len([bone for bone in rig.pose.bones for constraint in bone.constraints if constraint.type == "IK"]) == 4
    apply_pose(rig, "neutral")
    counts, shapes, dimensions = inspect_meshes(meshes, rig)
    assert set(spec["morphTargets"]) <= set(shapes), set(spec["morphTargets"]) - set(shapes)
    for name in spec["morphTargets"]:
        if name == "viseme_X":
            assert shapes[name] < 1e-7, "O visema X deve ser neutro"
        else:
            assert shapes[name] > 1e-5, f"Deslocamento de morph insuficiente: {name}"
    assert 1.3 <= dimensions[2] <= 1.7, dimensions
    report = {
        "blender_version": bpy.app.version_string,
        "blend": counts,
        "character_dimensions_xyz_m": dimensions,
        "bones": len(rig.data.bones),
        "deform_bones": sum(bone.use_deform for bone in rig.data.bones),
        "ik_constraints": 4,
        "shape_max_offsets_m": {name: round(shapes[name], 6) for name in spec["morphTargets"]},
        "pose_checks": test_pose(rig),
        "glb": verify_glb(staging / "sr-cifrao-p1-verificacao.glb", spec),
    }
    (staging / "premium-qa.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("P1_OK", json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
