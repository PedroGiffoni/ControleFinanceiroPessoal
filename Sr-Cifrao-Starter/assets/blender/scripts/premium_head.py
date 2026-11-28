"""Editable facial geometry for the approved Premium direction."""

from math import atan, atan2, cos, pi, sin, sqrt

import bmesh
import bpy
from mathutils import Matrix, Vector


EYE_LEVEL = 1.176
EYE_FORWARD = -0.106
EYE_RADII = (0.0395, 0.021, 0.047)

UPPER_BILL = (
    # Y, half width, seam height, upper height, lower depth
    (-0.073, 0.038, 1.096, .026, .010),
    (-0.097, 0.075, 1.081, .040, .010),
    (-0.122, 0.092, 1.069, .046, .013),
    (-0.153, 0.100, 1.057, .045, .012),
    (-0.185, 0.096, 1.057, .034, .011),
    (-0.217, 0.089, 1.061, .023, .011),
    (-0.247, 0.081, 1.067, .017, .010),
    (-0.270, 0.073, 1.077, .016, .010),
    (-0.289, 0.059, 1.086, .014, .009),
    (-0.304, 0.041, 1.092, .011, .008),
    (-0.313, 0.021, 1.093, .007, .005),
    (-0.316, 0.004, 1.092, .002, .002),
)
LOWER_BILL = (
    (-0.073, 0.037, 1.086, .010, .014),
    (-0.097, 0.073, 1.073, .010, .014),
    (-0.122, 0.090, 1.060, .009, .012),
    (-0.153, 0.097, 1.048, .011, .010),
    (-0.183, 0.090, 1.048, .013, .011),
    (-0.210, 0.081, 1.052, .014, .011),
    (-0.235, 0.067, 1.058, .013, .011),
    (-0.254, 0.047, 1.065, .010, .008),
    (-0.267, 0.023, 1.070, .007, .004),
    (-0.272, 0.004, 1.072, .002, .002),
)


def _mesh(name, vertices, faces, materials, bone="head", shades=None):
    data = bpy.data.meshes.new(name)
    data.from_pydata(vertices, [], faces)
    for material in materials:
        data.materials.append(material)
    for face in data.polygons:
        face.use_smooth = True
        if shades is not None:
            face.material_index = shades[face.index]
    normals = bmesh.new()
    normals.from_mesh(data)
    bmesh.ops.recalc_face_normals(normals, faces=list(normals.faces))
    normals.to_mesh(data)
    normals.free()
    data.update()
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj["sr_bone"] = bone
    return obj


def _interpolated(rows, divisions=2):
    """Catmull–Rom keeps the editable sculpt profiles continuous."""
    result = []
    for i in range(len(rows) - 1):
        neighbors = rows[max(i - 1, 0)], rows[i], rows[i + 1], rows[min(i + 2, len(rows) - 1)]
        for step in range(divisions):
            t = step / divisions
            result.append(tuple(
                .5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t
                      + (-a + 3 * b - 3 * c + d) * t ** 3)
                for a, b, c, d in zip(*neighbors, strict=True)
            ))
    return result + [rows[-1]]


def _ring_mesh(name, rings, materials, bone="head", color=None, caps=True):
    size = len(rings[0])
    faces = []
    shades = []
    for row in range(len(rings) - 1):
        for i in range(size):
            nxt = (i + 1) % size
            here = row * size
            there = here + size
            faces.append((here + i, here + nxt, there + nxt, there + i))
            shades.append(color(row, i) if color else 0)
    if caps:
        offset = (len(rings) - 1) * size
        faces.extend((tuple(reversed(range(size))), tuple(offset + i for i in range(size))))
        shades.extend((0, 0))
    return _mesh(name, [vertex for ring in rings for vertex in ring],
                 faces, materials, bone, shades)


def _round(name, center, radii, material, bone="head", angle=0.0, sides=24, steps=14):
    pivot = Vector(center)
    rotation = Matrix.Rotation(angle, 3, "X")
    rings = []
    for row in range(1, steps):
        latitude = pi * (row / steps - .5)
        rings.append([
            pivot + rotation @ Vector((
                radii[0] * cos(latitude) * cos(i * 2 * pi / sides),
                radii[1] * cos(latitude) * sin(i * 2 * pi / sides),
                radii[2] * sin(latitude),
            ))
            for i in range(sides)
        ])
    return _ring_mesh(name, rings, [material], bone)


def _sweep_sections(points, wide_axis, divisions):
    profile = _interpolated(points, divisions)
    axis = Vector(wide_axis)
    sections = []
    for i, row in enumerate(profile):
        x, y, z, width, depth = row
        center = Vector((x, y, z))
        a = profile[max(i - 1, 0)]
        b = profile[min(i + 1, len(profile) - 1)]
        tangent = Vector((b[0] - a[0], b[1] - a[1], b[2] - a[2])).normalized()
        broad = (axis - tangent * axis.dot(tangent)).normalized()
        thin = tangent.cross(broad)
        sections.append((center, broad, thin, max(width, .0003), max(depth, .0003)))
    return sections


def _ellipse_point(section, theta, offset=0.0):
    center, broad, thin, width, depth = section
    return center + broad * ((width + offset) * cos(theta)) + thin * ((depth + offset) * sin(theta))


def _sweep(name, points, wide_axis, material, sides=10, divisions=2):
    rings = [[_ellipse_point(section, i * 2 * pi / sides) for i in range(sides)]
             for section in _sweep_sections(points, wide_axis, divisions)]
    return _ring_mesh(name, rings, [material])


def _morphs(obj, transforms):
    basis = obj.shape_key_add(name="Basis", from_mix=False)
    for name, transform in transforms.items():
        target = obj.shape_key_add(name=name, from_mix=False)
        target.value = 0.0
        for original, vertex in zip(basis.data, target.data, strict=True):
            vertex.co = transform(original.co.copy())


def _skull(mat):
    sections = (
        (1.003, .040, .048, .009), (1.018, .058, .057, .008),
        (1.042, .083, .079, .006), (1.070, .117, .103, .004),
        (1.097, .139, .110, .003), (1.127, .136, .109, .001),
        (1.156, .127, .109, .002), (1.183, .123, .113, .002),
        (1.215, .117, .111, .006), (1.240, .103, .097, .009),
        (1.262, .082, .077, .012), (1.281, .047, .044, .015),
        (1.290, .008, .008, .015),
    )
    rings = []
    for z, width, depth, y in _interpolated(sections):
        ring = []
        for j in range(40):
            theta = j * 2 * pi / 40
            x = width * cos(theta)
            front = max(0.0, -sin(theta))
            cheek = .030 * front * (
                max(0.0, 1 - ((abs(x) - .088) / .056) ** 2)
                * max(0.0, 1 - ((z - 1.102) / .047) ** 2)
            )
            bridge = .019 * front * max(0, 1 - (x / .038) ** 2)
            bridge *= max(0, 1 - ((z - 1.162) / .064) ** 2)
            ring.append((x, y + depth * sin(theta) - cheek - bridge, z))
        rings.append(ring)
    skull = _ring_mesh("Cabeça · penas marfim", rings, [mat["ivory"]])

    def cheek_smile(co):
        region = max(0.0, 1 - abs(abs(co.x) - .085) / .05)
        region *= max(0.0, 1 - abs(co.z - 1.106) / .045)
        region *= max(0.0, min(1.0, -co.y / .10))
        co.z += .008 * region
        return co

    _morphs(skull, {"smile": cheek_smile})
    return skull


def _bill_shaper(lower, stretch, purse, opening):
    def mold(co):
        weight = max(0.0, min(1.0, (-co.y - .135) / .13))
        width_weight = max(0.0, min(1.0, (-co.y - .106) / .10))
        co.y -= stretch * weight
        co.x *= 1 - purse * width_weight
        if lower:
            co.z -= opening * weight
        else:
            co.z += max(0.0, opening) * .065 * weight
        return co
    return mold


def _bill(mat, lower=False):
    sections = LOWER_BILL if lower else UPPER_BILL
    profile = _interpolated(sections, divisions=3)
    rings = []
    side_count = 24
    for y, width, z, top, bottom in profile:
        corner = .042 * max(0.0, 1 - ((y + .119) / .084) ** 2) ** 1.6
        tip_shift = .008 * max(0, (-y - .18) / .136)
        rings.append([
            (
                tip_shift + width * cos(i * 2 * pi / side_count),
                y,
                z + (
                    top if sin(i * 2 * pi / side_count) >= 0 else bottom
                ) * sin(i * 2 * pi / side_count)
                + corner * abs(cos(i * 2 * pi / side_count)) ** 2.8
                * (1 - .085 * cos(i * 2 * pi / side_count)),
            )
            for i in range(side_count)
        ])

    def mouth_lining(row, i):
        inside = sin((i + .5) * 2 * pi / side_count)
        if lower:
            return int(row < len(rings) - 3 and inside > .63)
        return int(profile[row][0] > -.232 and inside < -.82)

    bill = _ring_mesh("Bico · inferior" if lower else "Bico · superior",
                      rings, [mat["amber"], mat["bill_dark"]],
                      "jaw" if lower else "head", mouth_lining)

    def smile(co):
        sides = min(1.0, abs(co.x) / .090) ** 3
        corners = max(0.0, 1 - abs(co.y + .143) / .086)
        co.z += .012 * corners * sides
        co.x *= 1 + .04 * corners
        return co

    syllables = {
        "A": (.000, .015, -.002), "B": (.002, .020, .014),
        "C": (.002, -.035, .033), "D": (.001, -.045, .051),
        "E": (.007, .115, .043), "F": (.012, .245, .021),
        "G": (-.004, .035, .008), "H": (-.002, .060, .032),
        "X": (.000, .000, .000),
    }
    morphs = {"viseme_" + letter: _bill_shaper(lower, *weights)
              for letter, weights in syllables.items()}
    _morphs(bill, {"smile": smile, **morphs})
    return bill


def _eye_surface(x, z):
    width, depth, height = EYE_RADII
    return EYE_FORWARD - depth * sqrt(max(.01, 1 - (x / width) ** 2 - (z / height) ** 2))


def _eye_disk(name, eye_x, center, radius, offset, mats, bone, rim=False):
    offset_x, offset_z = center
    u = 28
    vertices = [(eye_x + offset_x, _eye_surface(offset_x, offset_z) - offset,
                 EYE_LEVEL + offset_z)]
    radii = (.55, .91, 1.0) if rim else (1.0,)
    for ring in radii:
        for i in range(u):
            theta = i * 2 * pi / u
            x = offset_x + radius * ring * cos(theta)
            z = offset_z + radius * ring * sin(theta)
            vertices.append((eye_x + x, _eye_surface(x, z) - offset, EYE_LEVEL + z))
    faces = [(0, 1 + i, 1 + (i + 1) % u) for i in range(u)]
    shades = [0] * len(faces)
    for row in range(len(radii) - 1):
        a, b = 1 + row * u, 1 + (row + 1) * u
        for i in range(u):
            nxt = (i + 1) % u
            faces.append((a + i, b + i, b + nxt, a + nxt))
            shades.append(int(row == len(radii) - 2))
    return _mesh(name, vertices, faces, mats, bone, shades)


def _eyelid(eye_x, side, upper, mat):
    lateral = 1 if side == "L" else -1
    width, depth, height = EYE_RADII
    width *= 1.088
    depth *= 1.13
    height *= 1.068
    count = 32
    fractions = (0.0, .035, .13, .28, .53, .77, 1.0)

    def make_rings(closed):
        rings = []
        for fraction in fractions:
            ring = []
            for i in range(count):
                theta = i * 2 * pi / count
                bias = -.09 * lateral * sin(theta)
                if closed:
                    edge = (-.132 if upper else -.144) + bias
                else:
                    edge = (.615 if upper else -.85) + bias
                    edge += (-.205 if upper else .123) * (1 - max(0, cos(theta)))
                pole = 1.557 if upper else -1.557
                lat = edge + fraction * (pole - edge)
                ring.append((
                    eye_x + width * cos(lat) * sin(theta),
                    EYE_FORWARD - depth * cos(lat) * cos(theta),
                    EYE_LEVEL + height * sin(lat),
                ))
            rings.append(ring)
        return rings

    lash = mat.get("eyelash", mat["bill_dark"])

    def edge_tone(row, i):
        if row == 0 and cos((i + .5) * 2 * pi / count) > .25:
            return 2 if upper else 1
        if row == 1 and upper:
            return 1
        return 0

    obj = _ring_mesh("Pálpebra " + ("superior " if upper else "inferior ") + side,
                     make_rings(False),
                     [mat["ivory"], mat["feather_shade"], lash],
                     color=edge_tone, caps=False)
    obj.shape_key_add(name="Basis", from_mix=False)
    blink = obj.shape_key_add(name="blink_" + side, from_mix=False)
    blink.value = 0.0
    for key, position in zip(blink.data, (v for ring in make_rings(True) for v in ring), strict=True):
        key.co = position
    return obj


def _eye(sign, side, mat):
    x = .052 * sign
    bone = "eye." + side
    gaze = (-.010 if sign > 0 else -.006, .0058 if sign > 0 else .0075)
    catchlight = (gaze[0] - .006, gaze[1] + .0075)
    return [
        _round("Olho · esclera " + side, (x, EYE_FORWARD, EYE_LEVEL),
               EYE_RADII, mat["eye_white"], bone),
        _eye_disk("Olho · íris " + side, x, gaze, .0254, .0007,
                  [mat["iris"], mat["pupil"]], bone, rim=True),
        _eye_disk("Olho · pupila " + side, x, gaze, .0166, .0012,
                  [mat["pupil"]], bone),
        _eye_disk("Olho · brilho principal " + side, x, catchlight, .0038, .0017,
                  [mat["eye_white"]], bone),
        _eyelid(x, side, True, mat),
        _eyelid(x, side, False, mat),
    ]


def _brow(sign, side, mat):
    controls = (
        (.016, -.109, 1.223, .002, .005),
        (.033, -.105, 1.237, .010, .011),
        (.054, -.094, 1.242, .013, .013),
        (.078, -.080, 1.234, .012, .011),
        (.100, -.061, 1.218, .009, .009),
        (.114, -.036, 1.203, .001, .002),
    )
    brow = _sweep("Sobrancelha · " + side,
                  [(sign * x, y, z, w, d) for x, y, z, w, d in controls],
                  (0, 0, 1), mat["gray"])

    def lift(co):
        co.z += .017 - .026 * abs(co.x)
        co.y += .010
        return co

    def narrow(co):
        co.z -= .012 + .010 * (1 - abs(co.x) / .12)
        co.y -= .004
        return co

    _morphs(brow, {"brow_up": lift, "brow_down": narrow})
    return brow


def _gray_locks(sign, side, mat):
    locks = (
        ((.085, -.042, 1.238, .009, .009), (.116, -.046, 1.218, .023, .015),
         (.143, -.013, 1.206, .022, .021), (.157, .033, 1.210, .020, .017),
         (.161, .075, 1.227, .010, .009), (.152, .109, 1.242, .001, .001)),
        ((.095, -.054, 1.216, .009, .009), (.131, -.041, 1.191, .026, .019),
         (.153, -.004, 1.172, .029, .023), (.170, .052, 1.175, .022, .013),
         (.169, .090, 1.196, .013, .007), (.160, .127, 1.215, .001, .001)),
        ((.103, -.053, 1.185, .010, .006), (.134, -.038, 1.162, .024, .017),
         (.160, .005, 1.143, .026, .022), (.170, .057, 1.148, .019, .014),
         (.170, .097, 1.167, .011, .009), (.159, .136, 1.181, .001, .001)),
        ((.105, -.039, 1.157, .010, .008), (.136, -.026, 1.132, .025, .018),
         (.153, .008, 1.113, .025, .020), (.163, .058, 1.118, .019, .011),
         (.160, .095, 1.128, .010, .005), (.150, .126, 1.147, .001, .001)),
        ((.105, -.015, 1.129, .010, .008), (.127, -.009, 1.105, .023, .019),
         (.141, .021, 1.078, .025, .016), (.150, .063, 1.083, .018, .010),
         (.149, .095, 1.096, .008, .005), (.136, .114, 1.112, .001, .001)),
    )
    parts = []
    for index, points in enumerate(locks):
        name = f"Mecha grisalha {side}.{index + 1:02}"
        shift = sign * (-1) ** index
        sections = _sweep_sections([
            (sign * x, y + shift * .009 * taper ** 2, z + shift * .006 * taper ** 2,
             w * (1 + shift * .045), d)
            for i, (x, y, z, w, d) in enumerate(points)
            for taper in (i / (len(points) - 1),)
        ], (-.25 * sign, 0, 1), divisions=4)
        rings = [[_ellipse_point(section, i * 2 * pi / 18) for i in range(18)] for section in sections]
        parts.append(_ring_mesh(name, rings, [mat["gray_dark" if index in (3, 4) else "gray"]]))

        vertices, faces, shades = [], [], []
        for line, angle in enumerate((-.80, -.57, -.31, -.08, .17, .41, .65, .83)):
            offset = len(vertices)
            for step, section in enumerate(sections[2:-1]):
                _, broad, thin, size, _ = section
                outside = atan2(sign * thin.x, sign * broad.x)
                spread = angle * (0.60 + 0.4 * sin(pi * step / (len(sections) - 3)))
                width = min(.024, .00049 / size) * (.50 + .50 * sin(pi * step / (len(sections) - 3)))
                vertices.extend(_ellipse_point(section, outside + spread + edge, .00015)
                                for edge in (-width, width))
                if step:
                    i = offset + 2 * step
                    faces.append((i - 2, i - 1, i + 1, i))
                    shades.append(line % 2)
        parts.append(_mesh(name + " · estrias", vertices, faces,
                           [mat.get("hair_highlight", mat["gray"]), mat["gray_dark"]],
                           shades=shades))
    return parts


def _temple_creases(sign, side, mat):
    paths = (
        ((.086, -.080, 1.201, .0005), (.095, -.071, 1.198, .0012),
         (.104, -.059, 1.191, .0011), (.108, -.051, 1.184, .0004)),
        ((.087, -.087, 1.146, .0004), (.095, -.082, 1.142, .0011),
         (.104, -.069, 1.141, .0009), (.109, -.058, 1.143, .0004)),
    )
    return [
        _sweep(f"Ruga do olho {side}.{index + 1:02}", [
            (sign * x, y, z, width, .0009) for x, y, z, width in points
        ], (0, 0, 1), mat["feather_shade"], sides=6)
        for index, points in enumerate(paths)
    ]


def _wire(name, points, radius, mat):
    return _sweep(name, [(*point, radius, radius) for point in points],
                  (0, 1, 0), mat, sides=8, divisions=3)


def _spectacles(mat):
    frame = mat.get("spectacle_bronze", mat.get("spectacle_metal", mat["gold_dark"]))

    def oval(sign, theta):
        c, s = cos(theta), sin(theta)
        x = sign * .055 + .0450 * c
        y = -.150 + .015 * sign * c
        z = 1.141 + .0270 * s + .0070 * sign * c
        return Vector((x, y, z))

    pieces = []
    for sign, side in ((1, "L"), (-1, "R")):
        rings = []
        for i in range(48):
            theta = i * 2 * pi / 48
            center = oval(sign, theta)
            tangent = (oval(sign, theta + .001) - center).normalized()
            plane = Vector((0, 1, 0))
            axis = (plane - tangent * tangent.dot(plane)).normalized()
            binormal = tangent.cross(axis)
            rings.append([
                center + .00165 * (axis * cos(j * pi / 4) + binormal * sin(j * pi / 4))
                for j in range(8)
            ])
        vertices = [vertex for ring in rings for vertex in ring]
        faces = []
        for i in range(48):
            for j in range(8):
                n = (j + 1) % 8
                current, following = i * 8, ((i + 1) % 48) * 8
                faces.append((current + j, current + n, following + n, following + j))
        pieces.append(_mesh("Óculos · aro " + side, vertices, faces, [frame]))

        hinge = oval(sign, 0 if sign == 1 else pi)
        pieces.append(_round("Óculos · dobradiça " + side, hinge,
                             (.0037, .0028, .003), frame, sides=12, steps=8))
        pieces.append(_wire("Óculos · haste " + side, (
            hinge, (sign * .113, -.104, 1.153), (sign * .130, -.050, 1.158),
            (sign * .137, -.007, 1.156), (sign * .135, .030, 1.144),
        ), .00160, frame))
    pieces.append(_wire("Óculos · ponte única", (
        (-.010, -.165, 1.137), (-.006, -.164, 1.143), (0, -.163, 1.146),
        (.006, -.164, 1.143), (.010, -.165, 1.137),
    ), .00170, frame))
    return pieces


def _hat(mat):
    fabric = mat.get("hat_cloth", mat["gold_cloth"])
    cap = mat.get("hat_cap", mat["gold_dark"])

    def shape(z, rx, ry, t, theta):
        x = cos(theta)
        y = sin(theta)
        front = max(0.0, -y)
        brim = max(0.0, (rx - .141) / .042)
        return (
            -.006 - .036 * t + rx * x,
            .008 + .034 * t + ry * y,
            z + .176 * (rx * x) + (.010 * front ** 2 + .014 * x ** 2) * brim,
        )

    def profile_mesh(name, rows, paint, color=None, smooth_profile=True):
        rows = _interpolated(rows) if smooth_profile else rows
        rings = [[shape(z, rx, ry, t, i * 2 * pi / 48) for i in range(48)]
                 for z, rx, ry, t in rows]
        return _ring_mesh(name, rings, paint, color=color)

    brim = profile_mesh("Cartola · aba curva", (
        (1.263, .015, .013, 0), (1.261, .131, .112, 0), (1.257, .154, .130, 0),
        (1.259, .173, .144, 0), (1.266, .181, .151, 0), (1.274, .177, .149, 0),
        (1.275, .151, .131, 0), (1.270, .105, .091, 0), (1.271, .012, .011, 0),
    ), [fabric, mat["gold_dark"]],
       color=lambda row, _: int(row < 6))
    crown = profile_mesh("Cartola · copa dourada", (
        (1.268, .104, .087, .00), (1.280, .112, .094, .04),
        (1.309, .115, .096, .18), (1.351, .115, .095, .39),
        (1.394, .123, .100, .62), (1.442, .136, .114, .84),
        (1.465, .139, .119, .97), (1.473, .137, .118, 1.00),
        (1.478, .131, .112, 1.01), (1.481, .115, .098, 1.02),
        (1.486, .075, .064, 1.02), (1.489, .008, .007, 1.02),
    ), [fabric, cap],
       color=lambda row, _: int(row >= 15))
    band = profile_mesh("Cartola · faixa grafite", (
        (1.271, .1105, .092, .012), (1.279, .115, .096, .042),
        (1.301, .1175, .098, .14), (1.319, .118, .099, .23),
        (1.338, .118, .098, .32), (1.341, .117, .097, .34),
    ), [mat["graphite"]], smooth_profile=False)
    return [brim, crown, band]


def build_head(materials):
    """Create the head in world scale and declare its rig bindings."""
    parts = [_skull(materials), _bill(materials), _bill(materials, lower=True)]
    parts.extend(_hat(materials))
    for sign, side in ((1, "L"), (-1, "R")):
        parts.extend(_eye(sign, side, materials))
        parts.append(_brow(sign, side, materials))
        parts.extend(_temple_creases(sign, side, materials))
        parts.extend(_gray_locks(sign, side, materials))
        parts.append(_round("Bico · narina " + side, (sign * .030, -.142, 1.1046),
                            (.0041, .0060, .0018), materials["bill_dark"], angle=atan(.38),
                            sides=16, steps=8))
    parts.extend(_spectacles(materials))
    return parts
