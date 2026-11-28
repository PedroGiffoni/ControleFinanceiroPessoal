"""Importa os modelos do Conta Certa e salva um projeto editável no Blender.

Uso: blender --background --factory-startup --python tools/refinar_paru_blender.py
"""

from pathlib import Path
from runpy import run_path

import bpy
from mathutils import Vector


RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "build" / "paru-blender"
ASSETS = DESTINO / "malhas-base"


def importar(nome, cena, colecao):
    objetos_antes = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ASSETS / f"{nome}.glb"))
    objetos = set(bpy.data.objects) - objetos_antes
    for obj in objetos:
        for anterior in tuple(obj.users_collection):
            anterior.objects.unlink(obj)
        colecao.objects.link(obj)
    bpy.context.view_layer.update()
    return {obj.name: obj for obj in objetos}


def colecao(cena, nome):
    nova = bpy.data.collections.new(nome)
    cena.collection.children.link(nova)
    return nova


def costura(nome, pontos, objeto_pai, grupo, material, raio):
    curva = bpy.data.curves.new(nome, "CURVE")
    curva.dimensions = "3D"
    curva.resolution_u = 8
    curva.bevel_depth = raio
    curva.bevel_resolution = 3
    trecho = curva.splines.new("BEZIER")
    trecho.bezier_points.add(len(pontos) - 1)
    inversa = objeto_pai.matrix_world.inverted()
    for ponto, xyz in zip(trecho.bezier_points, pontos, strict=True):
        ponto.co = inversa @ Vector(xyz)
        ponto.handle_left_type = ponto.handle_right_type = "AUTO"
    obj = bpy.data.objects.new(nome, curva)
    grupo.objects.link(obj)
    obj.parent = objeto_pai
    curva.materials.append(material)


def acabamento(objetos, grupo, escuro):
    ouro = objetos["Broche do colete"].data.materials[0]
    tecido = bpy.data.materials.new("Linha de alfaiataria")
    tecido.diffuse_color = (.35, .23, .12, 1) if escuro else (.095, .12, .19, 1)
    tecido.use_nodes = True
    shader = tecido.node_tree.nodes.get("Principled BSDF")
    if shader:
        shader.inputs["Base Color"].default_value = tecido.diffuse_color
        shader.inputs["Roughness"].default_value = .86

    # Os pontos estão no espaço do modelo importado: X lateral, -Y à frente, Z para cima.
    corpo = objetos["Paru"]
    for lado in (-1, 1):
        costura("Pesponte da lapela", [(lado*x, y, z) for x, y, z in
                ((.24, -.29, 1.94), (.26, -.33, 1.82), (.17, -.34, 1.67),
                 (.13, -.32, 1.59))], corpo, grupo, tecido, .006)
        costura("Vivo do bolso", [(lado*x, y, z) for x, y, z in
                ((.24, -.195, 1.35), (.31, -.175, 1.34), (.38, -.145, 1.32))],
                corpo, grupo, tecido, .010)
    costura("Corrente do colete", [(.15, -.349, 1.49), (.23, -.348, 1.40),
            (.291, -.315, 1.40), (.325, -.278, 1.47)], corpo, grupo, ouro, .009)
    for obj in objetos.values():
        if obj.type == "MESH":
            for face in obj.data.polygons:
                face.use_smooth = True


def suavizar_acoes():
    for acao in bpy.data.actions:
        # O cifrão gira continuamente. Os gestos do personagem desaceleram
        # ao chegar a cada pose para evitar as mudanças bruscas de direção.
        if acao.name in {"girar", "erguer"}:
            continue
        for camada in acao.layers:
            for trecho in camada.strips:
                for canal in trecho.channelbags:
                    for curva in canal.fcurves:
                        for chave in curva.keyframe_points:
                            chave.interpolation = "BEZIER"
                            chave.handle_left_type = chave.handle_right_type = "AUTO_CLAMPED"


def exportar(grupo, nome):
    bpy.ops.object.select_all(action="DESELECT")
    for obj in grupo.objects:
        obj.select_set(True)
    bpy.ops.export_scene.gltf(
        filepath=str(DESTINO / f"{nome}.glb"),
        use_selection=True,
        export_format="GLB",
        export_animation_mode="NLA_TRACKS",
        export_nla_strips_merged_animation_name="",
        export_apply=True,
    )


def salvar(tema):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    cena = bpy.context.scene
    cena.name = f"Paru · tema {tema}"
    grupo = colecao(cena, "Paru")
    objetos = importar(f"paru-{tema}", cena, grupo)
    acabamento(objetos, grupo, tema == "escuro")
    grupo_cifrao = colecao(cena, "Cifrão")
    grupo_bengala = colecao(cena, "Bengala")
    cifrao = importar("cifrao", cena, grupo_cifrao)
    bengala = importar("bengala", cena, grupo_bengala)
    suavizar_acoes()
    exportar(grupo, f"paru-{tema}")
    if tema == "claro":
        exportar(grupo_cifrao, "cifrao")
        exportar(grupo_bengala, "bengala")
    objetos["Paru"].location.x = -.42
    cifrao["Cifrão"].location += Vector((.82, .15, 0))
    bengala["Bengala"].location += Vector((-1.06, -.10, 0))
    cena.frame_set(0)
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.object.select_all(action="DESELECT")
    objetos["Paru"].select_set(True)
    bpy.context.view_layer.objects.active = objetos["Paru"]
    bpy.ops.wm.save_as_mainfile(filepath=str(DESTINO / f"paru-{tema}.blend"))


if __name__ == "__main__":
    DESTINO.mkdir(parents=True, exist_ok=True)
    run_path(str(Path(__file__).with_name("gerar_paru_3d.py")))["main"](ASSETS)
    for tema in ("claro", "escuro"):
        salvar(tema)
