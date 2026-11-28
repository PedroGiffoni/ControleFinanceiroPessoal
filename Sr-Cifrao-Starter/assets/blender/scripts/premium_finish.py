"""Procedural micro-relief for the Blender master of the Premium character."""

from array import array


REST_COORDINATES = "sr_surface_position"

# Dimensions are in meters. Texture scale controls frequency and distance is
# the height of the bump. The same mesh coordinates are used in every pose.
FIBERS = {
    # xyz stretch, noise scale, strength, height
    "ivory": ((1.18, 1.03, 0.30), 265.0, 0.43, 0.00076),
    "feather_shade": ((1.18, 1.03, 0.30), 265.0, 0.42, 0.00072),
    "gray": ((1.03, 0.18, 1.48), 280.0, 0.44, 0.00082),
    "gray_dark": ((1.03, 0.18, 1.48), 280.0, 0.41, 0.00073),
    "amber": ((1.08, 1.00, 1.20), 345.0, 0.29, 0.00025),
    "wood": ((1.0, 1.0, 0.038), 250.0, 0.37, 0.00052),
    "wallet": ((1.0, 1.0, 1.0), 242.0, 0.36, 0.00044),
}

WEAVES = {
    # warp and weft frequency, strength, height
    "gold_cloth": ((99.0, 114.0), 0.45, 0.00052),
    "gold_light": ((113.0, 122.0), 0.31, 0.00038),
    "gold_dark": ((107.0, 120.0), 0.42, 0.00048),
    "graphite": ((123.0, 136.0), 0.32, 0.00038),
    "shirt": ((132.0, 146.0), 0.24, 0.00020),
    "hat_cloth": ((104.0, 113.0), 0.38, 0.00042),
}

# These values are scalar inputs so the exported Principled materials retain
# their base surface even when the procedural bump is not baked to a texture.
FINISH = {
    # roughness, specular, sheen, coat
    "ivory": (0.62, 0.28, 0.20, 0.0),
    "feather_shade": (0.65, 0.27, 0.16, 0.0),
    "gray": (0.55, 0.33, 0.20, 0.0),
    "gray_dark": (0.62, 0.31, 0.17, 0.0),
    "amber": (0.40, 0.35, 0.0, 0.12),
    "bill_dark": (0.49, 0.31, 0.0, 0.0),
    "gold_cloth": (0.56, 0.28, 0.17, 0.0),
    "gold_light": (0.43, 0.36, 0.10, 0.0),
    "gold_dark": (0.61, 0.28, 0.17, 0.0),
    "graphite": (0.56, 0.27, 0.17, 0.0),
    "shirt": (0.66, 0.27, 0.08, 0.0),
    "hat_cloth": (0.49, 0.35, 0.13, 0.0),
    "metal_gold": (0.28, 0.50, 0.0, 0.08),
    "spectacle_bronze": (0.34, 0.41, 0.0, 0.0),
    "wood": (0.49, 0.34, 0.0, 0.07),
    "wallet": (0.56, 0.31, 0.0, 0.0),
    "glass": (0.29, 0.12, 0.0, 0.0),
    "eye_white": (0.29, 0.36, 0.0, 0.03),
    "iris": (0.29, 0.42, 0.0, 0.04),
    "pupil": (0.19, 0.43, 0.0, 0.04),
}


def store_surface_coordinates(objects):
    """Capture the rest mesh in a point attribute before applying poses."""
    meshes = {obj.data for obj in objects if obj.type == "MESH"}
    for mesh in meshes:
        coords = mesh.attributes.get(REST_COORDINATES)
        if coords is None:
            coords = mesh.attributes.new(REST_COORDINATES, "FLOAT_VECTOR", "POINT")
        points = array("f", [0.0]) * (3 * len(mesh.vertices))
        mesh.vertices.foreach_get("co", points)
        coords.data.foreach_set("vector", points)


def surface_node(tree, kind, label, location):
    node = tree.nodes.new(kind)
    node.label = label
    node.location = location
    return node


def surface_coordinates(tree):
    coordinates = surface_node(tree, "ShaderNodeAttribute", "Repouso em metros", (-1150, 100))
    coordinates.attribute_name = REST_COORDINATES
    return coordinates.outputs["Vector"]


def fiber_height(tree, coordinates, dimensions, scale):
    direction = surface_node(tree, "ShaderNodeVectorMath", "Direção das fibras", (-925, 100))
    direction.operation = "MULTIPLY"
    direction.inputs[1].default_value = dimensions
    tree.links.new(coordinates, direction.inputs[0])

    noise = surface_node(tree, "ShaderNodeTexNoise", "Microtextura das fibras", (-680, 100))
    noise.inputs["Scale"].default_value = scale
    noise.inputs["Detail"].default_value = 2.2
    noise.inputs["Roughness"].default_value = 0.59
    tree.links.new(direction.outputs["Vector"], noise.inputs["Vector"])
    return noise.outputs["Fac"]


def weave_height(tree, coordinates, frequencies):
    threads = []
    for axis, scale, offset, label in zip("XZ", frequencies, (205, -155), ("Urdume", "Trama")):
        wave = surface_node(tree, "ShaderNodeTexWave", label, (-900, offset))
        wave.bands_direction = axis
        wave.inputs["Scale"].default_value = scale
        wave.inputs["Distortion"].default_value = 1.45
        wave.inputs["Detail Scale"].default_value = 0.61
        tree.links.new(coordinates, wave.inputs["Vector"])
        threads.append(wave.outputs["Fac"])

    interlacing = surface_node(tree, "ShaderNodeMath", "Entrelaçamento", (-620, 100))
    interlacing.operation = "MULTIPLY"
    for index, thread in enumerate(threads):
        tree.links.new(thread, interlacing.inputs[index])

    weave = surface_node(tree, "ShaderNodeTexNoise", "Variação natural do fio", (-620, -100))
    weave.inputs["Scale"].default_value = 91.0
    weave.inputs["Detail"].default_value = 2.2
    tree.links.new(coordinates, weave.inputs["Vector"])

    mix = surface_node(tree, "ShaderNodeMixRGB", "Altura da trama", (-370, 100))
    mix.inputs[0].default_value = 0.55
    tree.links.new(interlacing.outputs[0], mix.inputs[1])
    tree.links.new(weave.outputs["Fac"], mix.inputs[2])
    return mix.outputs[0]


def finish_materials(materials):
    """Tune highlights and add micro-bump to materials in the Blender master."""
    for key, material in materials.items():
        if key not in FINISH:
            continue
        roughness, specular, sheen, coat = FINISH[key]
        tree = material.node_tree
        principled = tree.nodes.get("Principled BSDF")
        material.roughness = roughness
        principled.inputs["Roughness"].default_value = roughness
        principled.inputs["Specular IOR Level"].default_value = specular
        principled.inputs["Sheen Weight"].default_value = sheen
        principled.inputs["Sheen Roughness"].default_value = 0.62
        principled.inputs["Coat Weight"].default_value = coat
        principled.inputs["Coat Roughness"].default_value = 0.37
        if key in {"ivory", "feather_shade", "amber"}:
            principled.inputs["Subsurface Weight"].default_value = 0.045
            principled.inputs["Subsurface Radius"].default_value = (1.0, 0.68, 0.43)
            principled.inputs["Subsurface Scale"].default_value = 0.008 if key == "amber" else 0.004
        if key not in FIBERS and key not in WEAVES:
            continue

        coordinates = surface_coordinates(tree)
        if key in FIBERS:
            dimensions, scale, strength, distance = FIBERS[key]
            height = fiber_height(tree, coordinates, dimensions, scale)
        else:
            scales, strength, distance = WEAVES[key]
            height = weave_height(tree, coordinates, scales)
        bump = surface_node(tree, "ShaderNodeBump", "Microrrelevo", (-165, 105))
        bump.inputs["Strength"].default_value = strength
        bump.inputs["Distance"].default_value = distance
        tree.links.new(height, bump.inputs["Height"])
        tree.links.new(bump.outputs["Normal"], principled.inputs["Normal"])
