"""Body and tailored costume for the Premium Sr. Cifrão.

Coordinates are meters in Blender: -Y is front and +X is anatomical left.
Rigid pieces carry an sr_bone binding. Continuous surfaces contain vertex weights.
"""

import math

import bmesh
import bpy
from mathutils import Vector
from mathutils.geometry import tessellate_polygon


TAU = math.tau
FRONT = Vector((0, -1, 0))


def _sample(profile, height):
    if height <= profile[0][0]:
        return profile[0][1:]
    for lower, upper in zip(profile, profile[1:]):
        if height <= upper[0]:
            amount = (height - lower[0]) / (upper[0] - lower[0])
            return tuple(a + (b - a) * amount for a, b in zip(lower[1:], upper[1:]))
    return profile[-1][1:]


def _weights(obj, stations):
    groups = {}
    for vertex, station in zip(obj.data.vertices, stations):
        for bone, amount in station:
            if amount <= 0:
                continue
            if bone not in groups:
                groups[bone] = obj.vertex_groups.new(name=bone)
            groups[bone].add([vertex.index], amount, 'REPLACE')


def _pair(first, second, amount):
    value = max(0.0, min(1.0, amount))
    return ((first, 1.0 - value), (second, value))


def _torso_station(z):
    if z <= 0.69:
        return _pair('pelvis', 'spine', (z - 0.56) / 0.13)
    return _pair('spine', 'chest', (z - 0.69) / 0.12)


def _ring_faces(count, points, cap=True):
    faces = []
    if cap:
        faces.append(tuple(reversed(range(points))))
    for ring in range(count - 1):
        offset = ring * points
        for j in range(points):
            nxt = (j + 1) % points
            faces.append((offset + j, offset + nxt, offset + points + nxt, offset + points + j))
    if cap:
        faces.append(tuple(range((count - 1) * points, count * points)))
    return faces


def _tube_points(rows, segments, reference=FRONT):
    centers = [Vector(row[:3]) for row in rows]
    positions = []
    for index, (center, row) in enumerate(zip(centers, rows)):
        tangent = (centers[min(index + 1, len(rows) - 1)] - centers[max(index - 1, 0)]).normalized()
        sideways = reference.cross(tangent)
        if sideways.length < 0.001:
            sideways = Vector((1, 0, 0)).cross(tangent)
        sideways.normalize()
        cross = tangent.cross(sideways).normalized()
        for step in range(segments):
            angle = TAU * step / segments
            positions.append(center + row[3] * math.cos(angle) * sideways + row[4] * math.sin(angle) * cross)
    return positions


def _catmull(points, steps):
    """Interpolate a rounded, periodic outline through its construction points."""
    result = []
    points = [Vector(point) for point in points]
    for index, a in enumerate(points):
        previous = points[index - 1]
        b = points[(index + 1) % len(points)]
        next_point = points[(index + 2) % len(points)]
        for step in range(steps):
            t = step / steps
            result.append(0.5 * ((2 * a) + (-previous + b) * t + (2 * previous - 5 * a + 4 * b - next_point) * t * t + (-previous + 3 * a - 3 * b + next_point) * t * t * t))
    return result


def _panel_surface(contour):
    """Fill the planar pattern before draping it over the front of the coat."""
    points = list(contour)
    boundary = list(range(len(contour)))
    triangles = tessellate_polygon([contour])
    for _ in range(2):
        midpoints = {}

        def midpoint(a, b):
            edge = min(a, b), max(a, b)
            if edge not in midpoints:
                midpoints[edge] = len(points)
                points.append((points[a] + points[b]) * .5)
            return midpoints[edge]

        refined = []
        for a, b, c in triangles:
            ab, bc, ca = midpoint(a, b), midpoint(b, c), midpoint(c, a)
            refined.extend(((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca)))
        triangles = refined
        boundary = [
            index for a, b in zip(boundary, boundary[1:] + boundary[:1])
            for index in (a, midpoint(a, b))
        ]
    return points, triangles, boundary


class PremiumBody:
    coat_profile = (
        (0.390, 0.178, 0.137, 0.041, 0.73),
        (0.425, 0.184, 0.140, 0.038, 0.64),
        (0.470, 0.179, 0.135, 0.036, 0.56),
        (0.515, 0.166, 0.126, 0.033, 0.44),
        (0.566, 0.153, 0.116, 0.028, 0.37),
        (0.622, 0.142, 0.107, 0.022, 0.29),
        (0.683, 0.139, 0.107, 0.018, 0.25),
        (0.735, 0.147, 0.113, 0.015, 0.25),
        (0.793, 0.163, 0.119, 0.012, 0.29),
        (0.836, 0.176, 0.121, 0.010, 0.35),
        (0.867, 0.180, 0.115, 0.012, 0.41),
        (0.897, 0.161, 0.096, 0.012, 0.46),
        (0.923, 0.113, 0.070, 0.010, 0.48),
        (0.948, 0.060, 0.051, 0.008, 0.50),
    )

    def __init__(self, materials):
        self.materials = materials
        self.objects = []

    def mesh(self, name, vertices, faces, material, bone=None, *, weights=None):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        topology = bmesh.new()
        topology.from_mesh(mesh)
        bmesh.ops.recalc_face_normals(topology, faces=topology.faces)
        topology.to_mesh(mesh)
        topology.free()
        obj = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(obj)
        obj.data.materials.append(self.materials[material])
        for poly in mesh.polygons:
            poly.use_smooth = True
        if bone is not None:
            obj['sr_bone'] = bone
        if weights is not None:
            _weights(obj, weights)
        self.objects.append(obj)
        return obj

    def tube(self, name, stations, material, bone=None, *, segments=12, weights=None, reference=FRONT):
        points = _tube_points(stations, segments, reference)
        vertex_weights = None if weights is None else [station for station in weights for _ in range(segments)]
        return self.mesh(name, points, _ring_faces(len(stations), segments), material, bone, weights=vertex_weights)

    def ball(self, name, center, radii, material, bone=None, *, segments=20, rings=10, blend=False):
        vertices = []
        for j in range(rings + 1):
            theta = 0.006 + (math.pi - 0.012) * j / rings
            for i in range(segments):
                angle = TAU * i / segments
                vertices.append((center[0] + radii[0] * math.sin(theta) * math.cos(angle), center[1] + radii[1] * math.sin(theta) * math.sin(angle), center[2] + radii[2] * math.cos(theta)))
        weights = [_torso_station(point[2]) for point in vertices] if blend else None
        return self.mesh(name, vertices, _ring_faces(rings + 1, segments), material, bone, weights=weights)

    def anatomy(self):
        torso = [
            (0, .033, .360, .044, .039),
            (0, .034, .375, .091, .058),
            (0, .034, .406, .120, .076),
            (0, .033, .445, .136, .091),
            (0, .030, .481, .142, .107),
            (0, .031, .513, .137, .104),
            (0, .030, .544, .127, .086),
            (0, .027, .587, .116, .073),
            (0, .025, .646, .110, .067),
            (0, .022, .711, .113, .069),
            (0, .018, .770, .129, .078),
            (0, .014, .820, .135, .076),
            (0, .012, .866, .113, .067),
            (0, .007, .895, .076, .047),
            (0, .005, .920, .034, .033),
        ]
        self.tube('Torso plumage', torso, 'ivory', segments=40, weights=[_torso_station(row[2]) for row in torso])
        neck = [
            (0, .006, .892, .061, .053),
            (0, .006, .920, .058, .050),
            (0, .004, .941, .049, .045),
            (0, .000, .957, .045, .045),
            (0, -.005, .976, .046, .049),
            (0, -.011, .993, .050, .054),
            (0, -.014, 1.010, .059, .062),
            (0, -.015, 1.027, .073, .069),
            (0, -.015, 1.044, .079, .069),
            (0, -.015, 1.062, .070, .061),
            (0, -.014, 1.078, .049, .049),
        ]
        neck_weights = [
            _pair('chest', 'neck', (row[2] - .895) / .06) if row[2] <= .984
            else _pair('neck', 'head', (row[2] - .984) / .064)
            for row in neck
        ]
        self.tube('Curved neck plumage', neck, 'ivory', segments=32, weights=neck_weights)
        feathers = (
            (-.058, .044, .215, .516), (.050, .042, .214, .525),
            (-.045, .052, .261, .561), (.044, .051, .252, .565),
            (-.018, .058, .280, .611), (.012, .052, .262, .665),
        )
        for index, (x, width, tip_y, tip_z) in enumerate(feathers):
            stations = [
                (x * .63, .104, .434, .023, .014),
                (x * .89, .151, .466, width * .90, .020),
                (x * 1.10, tip_y - .051, tip_z - .054, width, .014),
                (x * 1.16, tip_y - .018, tip_z - .016, width * .59, .008),
                (x * 1.30, tip_y - .006, tip_z - .003, width * .28, .0042),
                (x * 1.40, tip_y, tip_z, .0012, .0011),
            ]
            self.tube(f'Tail feather {index + 1:02}', stations, 'ivory' if index > 1 else 'feather_shade', 'pelvis', segments=12, reference=Vector((0, 0, 1)))

    def coat_point(self, z, t, inset=0.0):
        radius, depth, center, opening = _sample(self.coat_profile, z)
        angle = opening + t * (TAU - 2 * opening)
        drape = max(0.0, 1.0 - (z - .40) * 3.3)
        ripple = 1.0 + .025 * math.sin(4 * angle - .34) * drape
        shift = .006 * drape * math.sin(2 * angle + .42)
        return ((radius - inset) * math.sin(angle) * ripple, center - (depth - inset) * math.cos(angle) + shift, z)

    def coat_front(self, x, z, offset=0.0):
        radius, depth, center, _ = _sample(self.coat_profile, z)
        drape = max(0.0, 1.0 - (z - .40) * 3.3)
        fraction = max(-.99, min(.99, x / radius))
        angle = math.asin(fraction)
        for _ in range(3):
            ripple = 1.0 + .025 * math.sin(4 * angle - .34) * drape
            angle = math.asin(max(-.999, min(.999, fraction / ripple)))
        shift = .006 * drape * math.sin(2 * angle + .42)
        return (x, center - depth * math.cos(angle) + shift + offset, z)

    def piping(self, name, points, radius, material='graphite', bone=None):
        tube = [tuple(point) + (radius, radius) for point in points]
        weights = None if bone else [_torso_station(point[2]) for point in points]
        self.tube(name, tube, material, bone, weights=weights, segments=6)

    def jacket(self):
        columns, rows = 40, 26
        stride = columns + 1
        surface = []
        for row in range(rows + 1):
            for column in range(columns + 1):
                t = column / columns
                front_corner = math.exp(-((min(t, 1.0 - t) / .067) ** 2))
                edge_sweep = .006 * math.sin(TAU * t + .50)
                hem = .397 + .047 * front_corner + edge_sweep
                top = 0.940 + 0.005 * math.sin(math.pi * t)
                z = hem + (top - hem) * row / rows
                surface.append(self.coat_point(z, t))
        points = list(surface)
        for index, point in enumerate(surface):
            t = (index % stride) / columns
            points.append(self.coat_point(point[2], t, 0.006))
        count = len(surface)
        faces = []
        for row in range(rows):
            for column in range(columns):
                a = row * stride + column
                quad = (a, a + 1, a + 1 + stride, a + stride)
                faces.append(quad)
                faces.append(tuple(vertex + count for vertex in reversed(quad)))
        boundary = list(range(stride))
        boundary.extend(row * stride + columns for row in range(1, rows + 1))
        boundary.extend(rows * stride + column for column in range(columns - 1, -1, -1))
        boundary.extend(row * stride for row in range(rows - 1, 0, -1))
        for a, b in zip(boundary, boundary[1:] + boundary[:1]):
            faces.append((b, a, a + count, b + count))
        jacket = self.mesh('Tailored coat and lining', points, faces, 'gold_cloth', weights=[_torso_station(point[2]) for point in points])
        jacket.data.materials.append(self.materials['gold_dark'])
        for polygon in jacket.data.polygons:
            polygon.material_index = int(all(vertex >= count for vertex in polygon.vertices))

        edge = [surface[row * stride] for row in range(rows, -1, -1)]
        edge.extend(surface[1:stride])
        edge.extend(surface[row * stride + columns] for row in range(1, rows + 1))
        self.piping('Coat satin binding', edge, .0037)
        for direction in (-1, 1):
            name = 'L' if direction > 0 else 'R'
            t = .41 if direction > 0 else .59
            seam = [self.coat_point(.43 + .42 * step / 13, t, -.0012) for step in range(14)]
            self.piping(f'Back princess seam.{name}', seam, .0017, 'gold_dark')

    def panel(self, name, points, material, offset, *, thickness=.005, bone=None, edging=None, edge_span=None):
        contour = _catmull(points, 3)
        layout, triangles, boundary = _panel_surface(contour)
        outer = [self.coat_front(point.x, point.y, offset) for point in layout]
        inner = [(x, y + thickness, z) for x, y, z in outer]
        count = len(outer)
        faces = triangles + [tuple(index + count for index in reversed(face)) for face in triangles]
        faces.extend((a, a + count, b + count, b) for a, b in zip(boundary, boundary[1:] + boundary[:1]))
        vertices = outer + inner
        weights = None if bone else [_torso_station(point[2]) for point in vertices]
        panel = self.mesh(name, vertices, faces, material, bone, weights=weights)
        bevel = panel.modifiers.new('Rounded tailoring edge', 'BEVEL')
        bevel.width = thickness * 0.43
        bevel.segments = 2
        bevel.limit_method = 'ANGLE'
        bevel.harden_normals = True
        if edging:
            edge = outer[:len(contour)] + outer[:1]
            if edge_span is not None:
                edge = edge[3 * edge_span[0]:3 * edge_span[1] + 1]
            self.piping(f'{name} binding', edge, edging[1], edging[0], bone)

    def button(self, name, x, z, width, offset, bone=None):
        _, y, _ = self.coat_front(x, z, offset)
        self.ball(f'{name} rim', (x, y, z), (width, 0.004, width), 'gold_dark', bone, segments=12, rings=6, blend=bone is None)
        self.ball(f'{name} face', (x, y - .0025, z), (width * .82, 0.005, width * .82), 'metal_gold', bone, segments=12, rings=6, blend=bone is None)

    def tailoring(self):
        self.panel('Ivory shirt bib', [(-.049,.937), (-.030,.957), (.027,.957), (.048,.935), (.031,.854), (0,.801), (-.031,.854)], 'shirt', .006)
        for direction, side in ((1, 'L'), (-1, 'R')):
            def mirrored(points):
                return [(direction * x, z) for x, z in points]

            vest = [(.046,.920), (.081,.884), (.098,.777), (.106,.599), (.095,.565),
                    (.073,.525), (.039,.541), (.012,.584), (.007,.774), (.027,.855)]
            self.panel(f'Tailored vest.{side}', mirrored(vest), 'gold_light', .017, thickness=.006)
            lapel = [(.042,.950), (.075,.941), (.109,.915), (.125,.892), (.102,.875),
                     (.133,.863), (.116,.817), (.086,.779), (.055,.733), (.036,.675),
                     (.041,.729), (.047,.791), (.052,.860), (.038,.923)]
            self.panel(f'Notched coat lapel.{side}', mirrored(lapel), 'gold_dark', -.017,
                       thickness=.010, edging=('graphite', .00255), edge_span=(1, 9))
            collar = [(.012,.955), (.032,.976), (.055,.960), (.055,.943), (.044,.925), (.026,.901), (.018,.932)]
            self.panel(f'Shirt collar point.{side}', mirrored(collar), 'shirt', -.020, thickness=.008, bone='chest')
            pocket = [(.077,.586), (.119,.595), (.140,.586), (.146,.579),
                      (.136,.550), (.128,.546), (.079,.552), (.072,.559)]
            self.panel(f'Pocket flap.{side}', mirrored(pocket), 'gold_cloth', -.008,
                       thickness=.006, edging=('graphite', .00235), edge_span=(2, 7))
            bow = [(.008,.928), (.024,.939), (.051,.958), (.061,.952), (.064,.936),
                   (.059,.911), (.051,.901), (.041,.900), (.010,.916)]
            self.panel(f'Bow tie wing.{side}', mirrored(bow), 'graphite', -.039, thickness=.014, bone='chest')

        self.panel('Chest welt', [(.114,.817), (.154,.817), (.156,.802), (.114,.800)],
                   'gold_dark', -.004, thickness=.005, edging=('graphite', .0017), edge_span=(0, 1))
        self.panel('Pocket square', [(.118,.811), (.122,.836), (.129,.826), (.140,.846), (.149,.827), (.151,.813)],
                   'graphite', -.004, thickness=.004)
        _, bow_y, _ = self.coat_front(0, .930, -.040)
        self.ball('Bow tie knot', (0, bow_y,.930), (.019,.016,.017), 'graphite', 'chest', segments=18, rings=10)
        for index, height in enumerate((.754, .703, .650, .597)):
            self.button(f'Vest button {index + 1}', .014, height, .009, .001)
        self.button('Coat closing button', -.072, .646, .011, -.010)
        self.button('Shirt stud', 0, .846, .0055, .002)

    def sleeve(self, direction, side):
        upper, forearm = f'upper_arm.{side}', f'forearm.{side}'
        rows = [
            (.121,.011,.894,.024,.030), (.148,.011,.887,.043,.046),
            (.177,.011,.874,.054,.056), (.195,.007,.842,.054,.054),
            (.212,.003,.806,.050,.048), (.225,-.003,.762,.044,.046),
            (.232,-.008,.732,.041,.042), (.236,-.012,.721,.039,.041),
            (.240,-.016,.711,.041,.043), (.241,-.018,.699,.038,.039),
            (.244,-.023,.687,.040,.040), (.247,-.030,.669,.040,.041),
            (.248,-.043,.642,.038,.040), (.250,-.058,.620,.036,.039),
            (.251,-.068,.599,.036,.037), (.251,-.073,.590,.036,.036),
            (.252,-.079,.581,.033,.035), (.252,-.083,.574,.032,.034),
            (.252,-.086,.566,.030,.032), (.252,-.090,.558,.028,.030),
        ]
        rows = [(direction * x, y, z, a, b) for x, y, z, a, b in rows]
        weights = [_pair(upper, forearm, (0.774 - row[2]) / 0.145) for row in rows]
        sleeve = self.tube(f'Tailored sleeve.{side}', rows, 'gold_cloth', segments=18, weights=weights)
        sleeve.data.materials.append(self.materials['graphite'])
        sleeve.data.materials.append(self.materials['shirt'])
        for polygon in sleeve.data.polygons:
            last_ring = max(polygon.vertices) // 18
            if last_ring >= 18:
                polygon.material_index = 2
            elif last_ring >= 17:
                polygon.material_index = 1
        for index, height in enumerate((.613,.595)):
            self.ball(f'Sleeve button {index + 1}.{side}', (direction*.280,-.089,height), (.006,.005,.006), 'metal_gold', forearm, segments=12, rings=6)

    def hand(self, direction, side):
        bone = f'hand.{side}'
        palm = self.tube(f'Palm.{side}', [
            (direction*.252,-.095,.566,.027,.022),
            (direction*.252,-.101,.553,.030,.023),
            (direction*.254,-.104,.541,.034,.025),
            (direction*.254,-.108,.530,.035,.025),
            (direction*.254,-.110,.517,.033,.023),
            (direction*.254,-.113,.507,.027,.019),
            (direction*.254,-.116,.503,.015,.013),
        ], 'ivory', bone, segments=20)
        palm['sr_part'] = 'Palm follows the hand control'
        points, closed_points, faces = [], [], []

        def add_digit(opened, closed):
            start = len(points)
            points.extend(_tube_points(opened, 12))
            closed_points.extend(_tube_points(closed, 12))
            faces.extend(tuple(vertex + start for vertex in face) for face in _ring_faces(len(opened), 12))

        digits = ((-.022,.050,.011), (-.006,.057,.012), (.012,.053,.011), (.026,.040,.009))
        for index, (offset, length, radius) in enumerate(digits):
            x = direction * (.252 + offset)
            start_z = .526 + .0016 * index
            y = -.111 + .0018 * abs(index - 1)
            spread = direction * (offset * .22)
            opened = [
                (x, y, start_z, radius, radius * .95),
                (x+spread*.36, y-.004, start_z-length*.29, radius*.95, radius*.89),
                (x+spread*.71, y-.010, start_z-length*.57, radius*.85, radius*.81),
                (x+spread, y-.016, start_z-length*.84, radius*.71, radius*.69),
                (x+spread, y-.018, start_z-length*.95, radius*.47, radius*.46),
                (x+spread, y-.019, start_z-length, radius*.10, radius*.12),
            ]
            closed = [
                opened[0],
                (x+spread*.16, y-.009, start_z-length*.29, radius*.95, radius*.89),
                (x+spread*.22, y-.013, start_z-length*.49, radius*.85, radius*.81),
                (x+spread*.30, y-.008, start_z-length*.67, radius*.71, radius*.69),
                (x+spread*.33, y+.001, start_z-length*.69, radius*.46, radius*.46),
                (x+spread*.36, y+.007, start_z-length*.65, radius*.10, radius*.12),
            ]
            add_digit(opened, closed)

        thumb_open = [
            (direction*.231,-.102,.548,.014,.012),
            (direction*.220,-.109,.539,.014,.012),
            (direction*.215,-.118,.528,.012,.011),
            (direction*.220,-.129,.521,.009,.008),
            (direction*.224,-.134,.519,.002,.002),
        ]
        thumb_closed = [
            thumb_open[0],
            (direction*.220,-.110,.540,.014,.012),
            (direction*.218,-.121,.533,.012,.011),
            (direction*.222,-.128,.528,.009,.008),
            (direction*.227,-.130,.523,.002,.002),
        ]
        add_digit(thumb_open, thumb_closed)
        obj = self.mesh(f'Fingers.{side}', points, faces, 'ivory', bone)
        obj.shape_key_add(name='Basis', from_mix=False)
        grip = obj.shape_key_add(name='grip', from_mix=False)
        grip.value = 0.0
        for point, position in zip(grip.data, closed_points):
            point.co = position

    def leg(self, direction, side):
        thigh, shin, foot = f'thigh.{side}', f'shin.{side}', f'foot.{side}'
        rows = [
            (.084,.037,.456,.045,.046), (.087,.035,.415,.055,.055),
            (.094,.036,.371,.053,.052), (.098,.032,.330,.042,.046),
            (.101,.027,.298,.033,.034), (.103,.024,.277,.024,.026),
            (.104,.022,.256,.020,.022), (.104,.021,.228,.019,.021),
            (.106,.025,.194,.017,.019), (.108,.027,.155,.014,.017),
            (.108,.025,.122,.015,.018), (.108,.022,.099,.017,.021),
            (.108,.016,.079,.020,.024), (.108,.001,.062,.024,.026),
            (.108,-.012,.050,.026,.025),
        ]
        rows = [(direction * x, y, z, a, b) for x, y, z, a, b in rows]
        weights = []
        for row in rows:
            z = row[2]
            if z > .161:
                weights.append(_pair(thigh, shin, (.298 - z) / .088))
            else:
                weights.append(_pair(shin, foot, (.131 - z) / .054))
        segments = 24
        vertices = _tube_points(rows, segments)
        # The colored boundary follows the short, uneven edge of the leg plumage.
        for ring, depth in ((4, .004), (5, .008), (6, .002)):
            for step in range(segments):
                theta = TAU * step / segments
                vertex = vertices[ring * segments + step]
                vertex.z += depth * (.71 * math.sin(5 * theta + .3) + .29 * math.sin(9 * theta))
        leg = self.mesh(f'Plumage and leg.{side}', vertices, _ring_faces(len(rows), segments),
                        'ivory', weights=[station for station in weights for _ in range(segments)])
        leg.data.materials.append(self.materials['amber'])
        for polygon in leg.data.polygons:
            if max(polygon.vertices) // segments >= 6:
                polygon.material_index = 1

        outline = _catmull([
            (-.026,.044), (.001,.053), (.027,.046), (.044,.006), (.063,-.063),
            (.080,-.112), (.083,-.134), (.072,-.146), (.050,-.149), (.038,-.142),
            (.025,-.164), (.012,-.177), (-.007,-.179), (-.023,-.169), (-.033,-.157),
            (-.049,-.165), (-.069,-.158), (-.077,-.145), (-.065,-.113), (-.049,-.065), (-.039,-.013),
        ], 3)
        shell = []
        angle = direction * math.radians(7)
        cos_angle, sin_angle = math.cos(angle), math.sin(angle)
        sections = (
            (.18,.011,.0,0), (.77,.008,.0,0), (.96,.014,.005,0), (1.0,.021,.014,.002),
            (.93,.029,.028,.006), (.74,.037,.049,.007), (.41,.046,.079,.004), (.075,.052,.081,0),
        )
        for factor, height, heel_raise, relief in sections:
            for position in outline:
                depth = -.037 + factor * (position.y + .037)
                front = max(0.0, min(1.0, (-depth - .035) / .122))
                rise = max(0.0, min(1.0, (depth + .140) / .185)) ** 2
                toe_spacing = .020 + .033 * front
                skin_ridge = math.exp(-((abs(abs(factor * position.x) - toe_spacing) - toe_spacing * .46) / .014) ** 2)
                across = direction * factor * position.x
                pivot_depth = depth - .021
                shell.append((
                    direction*.108 + across*cos_angle - pivot_depth*sin_angle,
                    .021 + across*sin_angle + pivot_depth*cos_angle,
                    height + heel_raise*rise + relief*front*skin_ridge,
                ))
        self.mesh(f'Webbed foot.{side}', shell, _ring_faces(8, len(outline)), 'amber', foot)

    def build(self):
        self.anatomy()
        self.jacket()
        self.tailoring()
        for direction, side in ((1, 'L'), (-1, 'R')):
            self.sleeve(direction, side)
            self.hand(direction, side)
            self.leg(direction, side)
        return self.objects


def build_body(materials):
    """Create the Premium body and return its meshes in construction order."""
    return PremiumBody(materials).build()
