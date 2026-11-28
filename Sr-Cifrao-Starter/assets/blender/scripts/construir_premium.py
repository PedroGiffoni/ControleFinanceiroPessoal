"""Gera o mestre P1 e as provas do Sr. Cifrão a partir da geometria editável."""

import argparse
import sys
from pathlib import Path

import bpy
from mathutils import Vector

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))
sys.dont_write_bytecode = True

from premium_body import build_body
from premium_finish import finish_materials, store_surface_coordinates
from premium_head import build_head
from premium_props import build_props, set_props
from premium_rig import apply_pose, build_rig


PALETTE = {
    # nome, sRGB, rugosidade, metalicidade
    "ivory": ("Penas · marfim", "#F0E1CA", 0.59, 0.0),
    "feather_shade": ("Penas · sombra quente", "#D9C5AC", 0.62, 0.0),
    "amber": ("Bico e pés · âmbar", "#E89538", 0.38, 0.0),
    "bill_dark": ("Bico · âmbar profundo", "#9C4F25", 0.49, 0.0),
    "gold_cloth": ("Tecido · ouro fosco", "#C18730", 0.53, 0.025),
    "gold_light": ("Debrum · ouro claro", "#DFA950", 0.39, 0.16),
    "gold_dark": ("Lapela · castanho dourado", "#80532A", 0.56, 0.035),
    "metal_gold": ("Metal · ouro polido", "#F3B63A", 0.23, 0.86),
    "graphite": ("Contraste · grafite", "#292C32", 0.46, 0.0),
    "shirt": ("Camisa · algodão", "#FFF5DC", 0.61, 0.0),
    "wood": ("Bengala · madeira escura", "#654130", 0.44, 0.0),
    "glass": ("Lentes · transparente", "#E5DCCE", 0.19, 0.0),
    "eye_white": ("Olhos · esclera", "#FFF8ED", 0.32, 0.0),
    "iris": ("Olhos · íris castanha", "#56301C", 0.31, 0.0),
    "pupil": ("Olhos · pupila", "#160F0E", 0.24, 0.0),
    "gray": ("Tufos · prata", "#88858A", 0.57, 0.0),
    "gray_dark": ("Tufos · prata escura", "#5D5960", 0.63, 0.0),
    "hair_highlight": ("Tufos · reflexo prata", "#A9A7AC", 0.57, 0.0),
    "eyelash": ("Olhos · contorno castanho", "#30231F", 0.57, 0.0),
    "spectacle_bronze": ("Óculos · bronze escuro", "#5A3B23", 0.34, 0.62),
    "hat_cloth": ("Cartola · ouro de feltro", "#BD8B40", 0.52, 0.035),
    "hat_cap": ("Cartola · copa em ouro envelhecido", "#A66B2D", 0.64, 0.0),
    "wallet": ("Carteira · couro verde", "#245748", 0.55, 0.0),
    "paper": ("Cédula · papel", "#CDD8A0", 0.68, 0.0),
    "bank_ink": ("Cédula · impressão", "#41604C", 0.66, 0.0),
}

EXPRESSIONS = ("neutral", "happy", "thinking", "surprise", "worried", "proud", "listening", "explaining")
POSES = ("neutral", "greeting", "speaking", "wallet", "coin", "cane", "walk", "dollar")
HERO_VIEW = (-1.90, -3.33, 1.16)
HERO_TARGET = (-0.105, -0.025, 0.755)
POSE_VIEW = (-2.65, -4.4, 1.24)


def srgb_to_linear(value):
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def make_materials():
    materials = {}
    for key, (name, color, roughness, metallic) in PALETTE.items():
        rgb = [srgb_to_linear(int(color[index:index + 2], 16) / 255) for index in (1, 3, 5)]
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        alpha = 0.035 if key == "glass" else 1.0
        material.diffuse_color = (*rgb, alpha)
        material.roughness = roughness
        material.metallic = metallic
        principled = material.node_tree.nodes.get("Principled BSDF")
        principled.inputs["Base Color"].default_value = (*rgb, 1)
        principled.inputs["Roughness"].default_value = roughness
        principled.inputs["Metallic"].default_value = metallic
        principled.inputs["Alpha"].default_value = alpha
        if key in {"iris", "pupil"}:
            principled.inputs["Coat Weight"].default_value = 0.045
        if key == "hat_cap":
            principled.inputs["Specular IOR Level"].default_value = 0.22
        if key == "glass":
            principled.inputs["Specular IOR Level"].default_value = 0.15
            material.surface_render_method = "BLENDED"
        materials[key] = material
    return materials


def aim(obj, target):
    obj.rotation_euler = (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()


def add_light(collection, name, position, energy, size, color):
    light = bpy.data.lights.new(name, "AREA")
    light.energy = energy
    light.shape = "DISK"
    light.size = size
    light.color = color
    obj = bpy.data.objects.new(name, light)
    collection.objects.link(obj)
    obj.location = position
    aim(obj, (0, 0, 0.84))


def make_studio(scene, samples):
    studio = bpy.data.collections.new("Estúdio · provas P1")
    scene.collection.children.link(studio)
    camera = bpy.data.objects.new("Câmera · estúdio", bpy.data.cameras.new("Câmera · estúdio"))
    studio.objects.link(camera)
    camera.data.type = "ORTHO"
    camera.data.clip_start = 0.01
    scene.camera = camera
    add_light(studio, "Luz principal", (-2.35, -3.25, 3.35), 345, 2.38, (1.0, 0.91, 0.81))
    add_light(studio, "Preenchimento", (2.3, -2.45, 2.05), 96, 2.7, (0.86, 0.92, 1.0))
    add_light(studio, "Luz de recorte", (0.7, 2.15, 2.90), 180, 2.05, (1.0, 0.94, 0.83))
    scene.world = bpy.data.worlds.new("Ambiente neutro")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.45, 0.45, 0.45, 1)
    scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.30
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.length_unit = "METERS"
    scene.render.engine = "CYCLES"
    scene.cycles.device = "CPU"
    scene.cycles.samples = samples
    scene.cycles.preview_samples = 12
    scene.cycles.use_denoising = True
    scene.cycles.max_bounces = 5
    scene.cycles.transparent_max_bounces = 6
    scene.render.film_transparent = True
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.resolution_percentage = 100
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.12
    return camera


def place_camera(camera, location, target, scale, lens=None):
    camera.location = location
    aim(camera, target)
    camera.data.type = "PERSP" if lens else "ORTHO"
    if lens:
        camera.data.lens = lens
    else:
        camera.data.ortho_scale = scale


def render(scene, path, pixels):
    scene.render.resolution_x = pixels
    scene.render.resolution_y = pixels
    scene.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


def render_proofs(scene, camera, rig, props, staging, mode):
    apply_pose(rig, "cane")
    render(scene, staging / "sr-cifrao-premium.png", 1100 if mode == "tudo" else 780)
    set_props(props, set())
    place_camera(camera, (-1.03, -1.83, 1.29), (-0.023, -0.062, 1.225), None, lens=100)
    render(scene, staging / "retrato-premium.png", 840 if mode == "tudo" else 620)
    if mode == "principal":
        return

    apply_pose(rig, "neutral")
    center_z = 0.77
    views = (
        ("frente", (0, -5, center_z)),
        ("perfil", (-5, 0, center_z)),
        ("costas", (0, 5, center_z)),
        ("tres-quartos", (-2.65, -4.4, center_z)),
    )
    for name, position in views:
        set_props(props, {"Cane"})
        place_camera(camera, position, (0, 0, center_z), 1.77)
        render(scene, staging / f"vista-{name}.png", 410)

    for pose in EXPRESSIONS:
        apply_pose(rig, pose)
        set_props(props, {"Cane"})
        target = (0, -0.066, 1.235)
        place_camera(camera, (-1.35, -4.4, 1.34), target, 0.69)
        render(scene, staging / f"expressao-{pose}.png", 350)

    resting_dollar = props["DollarSign"].location.copy()
    for pose in POSES:
        apply_pose(rig, pose)
        visible = {
            "neutral": {"Cane"},
            "greeting": {"Cane"},
            "speaking": {"Cane"},
            "wallet": {"Wallet", "Banknote"},
            "coin": {"Coin"},
            "cane": {"Cane"},
            "walk": {"Cane"},
            "dollar": {"DollarSign"},
        }[pose]
        set_props(props, visible, open_wallet=pose == "wallet")
        props["DollarSign"].location = (-0.48, -0.14, 1.12) if pose == "dollar" else resting_dollar
        place_camera(camera, POSE_VIEW, (-0.05, -0.01, 0.77), 1.92)
        render(scene, staging / f"pose-{pose}.png", 410)


def open_on_character(rig):
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    for screen in bpy.data.screens:
        for area in screen.areas:
            if area.type == "VIEW_3D":
                view = area.spaces.active
                view.region_3d.view_perspective = "CAMERA"
                view.overlay.show_overlays = False
                view.shading.color_type = "MATERIAL"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--destino", type=Path, required=True)
    parser.add_argument("--renders", choices=("nenhum", "principal", "tudo"), default="tudo")
    parser.add_argument("--amostras", type=int, default=24)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
    staging = args.destino.resolve()
    staging.mkdir(parents=True, exist_ok=True)

    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.name = "Sr. Cifrão · C Premium · revisão 2"
    character = bpy.data.collections.new("Avatar")
    scene.collection.children.link(character)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[character.name]
    root = bpy.data.objects.new("AvatarRoot", None)
    root.empty_display_type = "PLAIN_AXES"
    root.empty_display_size = 0.16
    root["Direção"] = "C — Premium, aprovada por Pedro"
    root["Fase"] = "P1 · refinamento do modelo a partir da referência 2D"
    character.objects.link(root)

    materials = make_materials()
    finish_materials(materials)
    build_body(materials)
    build_head(materials)
    rig = build_rig(root)
    props = build_props(root, materials)
    store_surface_coordinates(character.all_objects)
    apply_pose(rig, "cane")
    set_props(props, {"Cane", "DollarSign"})
    camera = make_studio(scene, args.amostras)
    place_camera(camera, HERO_VIEW, HERO_TARGET, None, lens=73)
    scene.render.filepath = "//sr-cifrao-premium.png"
    scene.render.resolution_x = scene.render.resolution_y = 1100
    open_on_character(rig)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(staging / "sr-cifrao-premium.blend"), compress=True)

    if args.renders != "nenhum":
        render_proofs(scene, camera, rig, props, staging, args.renders)


if __name__ == "__main__":
    main()
