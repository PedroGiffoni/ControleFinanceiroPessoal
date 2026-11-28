import math

import bpy
from mathutils import Vector


def attach(obj, parent, location=(0, 0, 0), rotation=(0, 0, 0)):
    obj.parent = parent
    obj.matrix_parent_inverse.identity()
    obj.location = location
    obj.rotation_euler = rotation
    return obj


def empty(name, parent, location=(0, 0, 0)):
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.empty_display_size = 0.013
    return attach(obj, parent, location)


def prepare(obj, name, material):
    obj.name = name
    obj.data.name = name
    obj.data.materials.append(material)
    return obj


def bevel(obj, width, segments=3):
    modifier = obj.modifiers.new("Cantos arredondados", "BEVEL")
    modifier.width = width
    modifier.segments = segments
    modifier.harden_normals = True
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=modifier.name)


def rounded_box(name, parent, material, location, size, radius):
    bpy.ops.mesh.primitive_cube_add(size=1)
    obj = prepare(bpy.context.object, name, material)
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    bevel(obj, radius)
    return attach(obj, parent, location)


def sphere(name, parent, material, location, scale):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=18, ring_count=10, radius=1)
    obj = prepare(bpy.context.object, name, material)
    for vertex in obj.data.vertices:
        vertex.co = [value * factor for value, factor in zip(vertex.co, scale)]
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return attach(obj, parent, location)


def rod(name, parent, material, start, end, start_radius, end_radius):
    start, end = Vector(start), Vector(end)
    direction = end - start
    bpy.ops.mesh.primitive_cone_add(
        vertices=20, radius1=start_radius, radius2=end_radius, depth=direction.length
    )
    obj = prepare(bpy.context.object, name, material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = len(polygon.vertices) == 4
    return attach(obj, parent, (start + end) * 0.5, direction.to_track_quat("Z", "Y").to_euler())


def build_cane(socket, materials):
    root = empty("Cane", socket)
    metal, wood = materials["metal_gold"], materials["wood"]
    tip = (-0.038, 0.016, -0.496)
    rod("Cane · madeira", root, wood, tip, (0, 0, -0.011), 0.0064, 0.0095)
    rod("Cane · virola", root, metal, (-0.039, 0.017, -0.520), tip, 0.0071, 0.0076)
    rod("Cane · colar", root, metal, (-0.003, 0.001, -0.050), (0.003, -0.004, -0.020), 0.0097, 0.013)
    sphere("Cane · pomo", root, metal, (0.005, -0.008, -0.008), (0.019, 0.018, 0.019))
    return root


def build_wallet(socket, materials):
    root = empty("Wallet", socket, (0, -0.023, 0.024))
    leather, edge = materials["wallet"], materials["wood"]
    outer = (0.103, 0.009, 0.068)
    rounded_box("Wallet · costas", root, leather, (0, 0.005, 0.003), outer, 0.005)
    rounded_box("Wallet · bolso interno", root, edge, (0, -0.001, -0.006), (0.090, 0.004, 0.044), 0.002)
    hinge = empty("WalletHinge", root, (0, -0.004, -0.028))
    rounded_box("Wallet · aba", hinge, leather, (0, -0.006, 0.032), outer, 0.005)
    rounded_box("Wallet · costura", hinge, edge, (0, -0.011, 0.056), (0.083, 0.0015, 0.002), 0.0006)
    sphere("Wallet · fecho", hinge, materials["gold_dark"], (0.034, -0.012, 0.032), (0.0035, 0.0014, 0.0035))
    return root


def build_banknote(socket, materials):
    root = empty("Banknote", socket, (0, -0.004, 0.024))
    paper, ink = materials["paper"], materials["bank_ink"]
    rounded_box("Banknote · papel", root, paper, (0, 0, 0), (0.069, 0.0014, 0.031), 0.00055)
    for side in (-1, 1):
        rounded_box("Banknote · filete", root, ink, (0, -0.0010, side * 0.009),
                    (0.056, 0.0005, 0.001), 0.0002)
    for offset in (-0.024, 0.024):
        sphere("Banknote · roseta", root, ink, (offset, -0.0011, 0), (0.0038, 0.00035, 0.004))
    sphere("Banknote · cartela", root, ink, (0, -0.0011, 0), (0.009, 0.00035, 0.006))
    return root


def build_coin(socket, materials):
    root = empty("Coin", socket, (0, -0.001, 0.022))
    metal, rim = materials["metal_gold"], materials["gold_light"]
    disc = rod("Coin · corpo", root, metal, (0, 0.0024, 0), (0, -0.0024, 0), 0.022, 0.022)
    bevel(disc, 0.0013, 3)
    rod("Coin · campo", root, rim, (0, -0.0022, 0), (0, -0.0029, 0), 0.0175, 0.017)
    badge = rounded_box("Coin · relevo", root, metal, (0, -0.0031, 0), (0.010, 0.0012, 0.010), 0.0005)
    badge.rotation_euler.y = math.pi / 4
    return root


def build_dollar(root, material):
    shape = bpy.data.curves.new("DollarSign", "FONT")
    shape.body = "$"
    shape.align_x = "CENTER"
    shape.align_y = "CENTER"
    shape.extrude = 0.081
    shape.bevel_depth = 0.018
    shape.bevel_resolution = 5
    shape.resolution_u = 18
    obj = bpy.data.objects.new("DollarSign", shape)
    bpy.context.collection.objects.link(obj)
    bpy.ops.object.select_all(action="DESELECT")
    bpy.context.view_layer.objects.active = obj
    obj.select_set(True)
    bpy.ops.object.convert(target="MESH")
    obj = bpy.context.object
    coordinates = [vertex.co.copy() for vertex in obj.data.vertices]
    minimum = Vector([min(point[axis] for point in coordinates) for axis in range(3)])
    maximum = Vector([max(point[axis] for point in coordinates) for axis in range(3)])
    center = (minimum + maximum) * 0.5
    scale = 0.306 / (maximum.y - minimum.y)
    for vertex in obj.data.vertices:
        vertex.co = (vertex.co - center) * scale
    obj.data.materials.append(material)
    return attach(obj, root, (-0.49, 0.009, 1.008), (math.pi / 2, 0, -0.06))


def build_props(root, materials):
    return {
        "Cane": build_cane(bpy.data.objects["Socket_Cane"], materials),
        "Wallet": build_wallet(bpy.data.objects["Socket_Wallet"], materials),
        "Banknote": build_banknote(bpy.data.objects["Socket_Banknote"], materials),
        "Coin": build_coin(bpy.data.objects["Socket_Coin"], materials),
        "DollarSign": build_dollar(root, materials["metal_gold"]),
    }


def set_props(props, visible, open_wallet=False):
    for name, root in props.items():
        active = name in visible
        for obj in [root, *root.children_recursive]:
            obj.hide_render = not active
            obj.hide_set(not active)
    bpy.data.objects["WalletHinge"].rotation_euler.x = math.radians(42) if open_wallet else 0
