"""Deterministic COLLADA 1.4 geometry writer.

The writer keeps geometric POSITION vertices separate from render vertices, so
UV/normal seams are represented by independent primitive indices.
"""
from __future__ import annotations

from math import isfinite
from pathlib import Path, PurePosixPath
from urllib.parse import quote, unquote, urlsplit
import xml.etree.ElementTree as ET

_NS = "http://www.collada.org/2005/11/COLLADASchema"
ET.register_namespace("", _NS)


def _tag(name: str) -> str:
    return f"{{{_NS}}}{name}"


def _numbers(values):
    return " ".join(format(float(value), ".9g") for value in values)


def _validate_material_color(color, name):
    try:
        values = tuple(float(value) for value in color)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"Material {name!r} diffuse color must contain four finite values in [0, 1]") from exc
    if len(values) != 4 or not all(isfinite(value) and 0.0 <= value <= 1.0 for value in values):
        raise ValueError(f"Material {name!r} diffuse color must contain four finite values in [0, 1]")
    return values


def _validate_material_texture_uri(uri):
    if not isinstance(uri, str) or not uri.strip():
        raise ValueError("unsafe material texture URI: expected a non-empty relative path")
    decoded = unquote(uri)
    path = PurePosixPath(decoded)
    if (
        "\\\\" in decoded or ":" in decoded or "?" in decoded or "#" in decoded
        or path.is_absolute() or decoded.startswith("/")
        or any(part in {"", ".", ".."} for part in decoded.split("/"))
    ):
        raise ValueError(f"unsafe material texture URI {uri!r}")
    return uri


def _validate_mesh(mesh):
    if not mesh.geometry_id:
        raise ValueError("geometry_id must not be empty")
    if not mesh.positions or not mesh.render_positions or not mesh.render_triangles:
        raise ValueError(f"Geometry {mesh.geometry_id} must contain positions and triangles")
    if len(mesh.render_position_indices) != len(mesh.render_positions):
        raise ValueError("render_position_indices cardinality mismatch")
    if any(len(p) != 3 or not all(isfinite(float(v)) for v in p) for p in mesh.positions):
        raise ValueError("positions must contain finite 3D coordinates")
    if any(i < 0 or i >= len(mesh.positions) for i in mesh.render_position_indices):
        raise ValueError("render position index out of range")
    if any(len(t) != 3 or any(i < 0 or i >= len(mesh.render_positions) for i in t)
           for t in mesh.render_triangles):
        raise ValueError("render triangle index out of range")


def _source(parent, source_id, records, params):
    source = ET.SubElement(parent, _tag("source"), {"id": source_id})
    flat = [value for record in records for value in record]
    array = ET.SubElement(source, _tag("float_array"),
                          {"id": source_id + "-array", "count": str(len(flat))})
    array.text = _numbers(flat)
    common = ET.SubElement(source, _tag("technique_common"))
    accessor = ET.SubElement(common, _tag("accessor"), {
        "source": "#" + source_id + "-array",
        "count": str(len(records)), "stride": str(len(records[0])),
    })
    for param in params:
        ET.SubElement(accessor, _tag("param"), {"name": param, "type": "float"})



def _append_material_libraries(root, meshes, texture_uris):
    records = {}
    for mesh in meshes:
        name = getattr(mesh, "material_name", None)
        if not name:
            continue
        color = _validate_material_color(
            getattr(mesh, "material_diffuse_color", (1, 1, 1, 1)), name)
        uri = (texture_uris or {}).get(name)
        if uri is not None:
            uri = _validate_material_texture_uri(uri)
        if name in records and records[name] != (color, uri):
            raise ValueError(f"Conflicting definitions for COLLADA material {name!r}")
        records[name] = (color, uri)
    if not records:
        return
    images = ET.SubElement(root, _tag("library_images"))
    effects = ET.SubElement(root, _tag("library_effects"))
    materials = ET.SubElement(root, _tag("library_materials"))
    ids = {}
    for index, (name, (color, uri)) in enumerate(sorted(records.items())):
        key = f"slf-material-{index:04d}"
        ids[name] = key + "-material"
        if uri:
            image_id = key + "-image"
            image = ET.SubElement(images, _tag("image"), {"id": image_id, "name": name})
            ET.SubElement(image, _tag("init_from")).text = quote(uri.replace("\\", "/"), safe="/%")
        effect_id = key + "-effect"
        effect = ET.SubElement(effects, _tag("effect"), {"id": effect_id, "name": name})
        profile = ET.SubElement(effect, _tag("profile_COMMON"))
        if uri:
            surface_sid, sampler_sid = key + "-surface", key + "-sampler"
            surface_param = ET.SubElement(profile, _tag("newparam"), {"sid": surface_sid})
            surface = ET.SubElement(surface_param, _tag("surface"), {"type": "2D"})
            ET.SubElement(surface, _tag("init_from")).text = image_id
            sampler_param = ET.SubElement(profile, _tag("newparam"), {"sid": sampler_sid})
            sampler = ET.SubElement(sampler_param, _tag("sampler2D"))
            ET.SubElement(sampler, _tag("source")).text = surface_sid
        technique = ET.SubElement(profile, _tag("technique"), {"sid": "common"})
        shader = ET.SubElement(technique, _tag("lambert"))
        diffuse = ET.SubElement(shader, _tag("diffuse"))
        if uri:
            ET.SubElement(diffuse, _tag("texture"), {"texture": sampler_sid, "texcoord": "CHANNEL0"})
        else:
            ET.SubElement(diffuse, _tag("color")).text = _numbers(color)
        material = ET.SubElement(materials, _tag("material"), {"id": ids[name], "name": name})
        ET.SubElement(material, _tag("instance_effect"), {"url": "#" + effect_id})
    # COLLADA 1.4 library order is significant to strict consumers.
    ordered = ("library_images", "library_effects", "library_materials")
    geometry_index = next((i for i, child in enumerate(root)
                           if child.tag == _tag("library_geometries")), len(root))
    for offset, local_name in enumerate(ordered):
        element = next((child for child in root if child.tag == _tag(local_name)), None)
        if element is not None:
            root.remove(element)
            root.insert(geometry_index + offset, element)
    return ids


def _bind_mesh_material(instance, mesh, material_ids):
    name = getattr(mesh, "material_name", None)
    if not name or not material_ids or name not in material_ids:
        return
    bind = ET.SubElement(instance, _tag("bind_material"))
    common = ET.SubElement(bind, _tag("technique_common"))
    ET.SubElement(common, _tag("instance_material"), {
        "symbol": name, "target": "#" + material_ids[name],
    })
    ET.SubElement(common[-1], _tag("bind_vertex_input"), {
        "semantic": "CHANNEL0", "input_semantic": "TEXCOORD", "input_set": "0",
    })


def serialize_collada_geometry(meshes, *, unit_meter=1.0, up_axis="Z_UP", material_texture_uris=None) -> str:
    """Serialize meshes as COLLADA 1.4 geometry; no skin or scene is implied."""
    if not isfinite(unit_meter) or unit_meter <= 0:
        raise ValueError("unit_meter must be finite and positive")
    if up_axis not in {"X_UP", "Y_UP", "Z_UP"}:
        raise ValueError(f"Unsupported up_axis {up_axis!r}")
    root = ET.Element(_tag("COLLADA"), {"version": "1.4.1"})
    asset = ET.SubElement(root, _tag("asset"))
    contributor = ET.SubElement(asset, _tag("contributor"))
    ET.SubElement(contributor, _tag("authoring_tool")).text = "SL-RAG"
    ET.SubElement(asset, _tag("unit"), {"name": "meter", "meter": format(unit_meter, ".9g")})
    ET.SubElement(asset, _tag("up_axis")).text = up_axis
    library = ET.SubElement(root, _tag("library_geometries"))
    seen = set()
    for mesh in meshes:
        _validate_mesh(mesh)
        if mesh.geometry_id in seen:
            raise ValueError(f"Duplicate geometry id {mesh.geometry_id!r}")
        seen.add(mesh.geometry_id)
        geometry = ET.SubElement(library, _tag("geometry"),
                                 {"id": mesh.geometry_id, "name": mesh.geometry_id})
        node = ET.SubElement(geometry, _tag("mesh"))
        pos_id = mesh.geometry_id + "-positions"
        _source(node, pos_id, mesh.positions, ("X", "Y", "Z"))
        normals = mesh.render_normals
        has_normals = bool(normals) and len(normals) == len(mesh.render_positions) and all(
            n is not None and len(n) >= 3 for n in normals)
        if has_normals:
            _source(node, mesh.geometry_id + "-normals",
                    tuple(tuple(n[:3]) for n in normals), ("X", "Y", "Z"))
        uv_sets = dict(mesh.render_texcoords)
        valid_uv = {}
        for set_id, records in sorted(uv_sets.items()):
            if len(records) != len(mesh.render_positions) or any(
                uv is None or len(uv) < 2 for uv in records
            ):
                raise ValueError(f"UV set {set_id} is incomplete for geometry {mesh.geometry_id}")
            uv_id = f"{mesh.geometry_id}-uv{set_id}"
            width = len(records[0])
            if any(len(uv) != width for uv in records):
                raise ValueError(f"UV set {set_id} has inconsistent tuple widths")
            _source(node, uv_id, records, tuple(("S", "T", "P")[:width]))
            valid_uv[set_id] = uv_id
        vertices = ET.SubElement(node, _tag("vertices"), {"id": mesh.geometry_id + "-vertices"})
        ET.SubElement(vertices, _tag("input"), {
            "semantic": "POSITION", "source": "#" + pos_id})
        for primitive_group in (mesh.render_triangles,):
            tri_attrs = {"count": str(len(primitive_group))}
            if getattr(mesh, "material_name", None):
                tri_attrs["material"] = mesh.material_name
            triangles = ET.SubElement(node, _tag("triangles"), tri_attrs)
            ET.SubElement(triangles, _tag("input"), {
                "semantic": "VERTEX", "source": "#" + mesh.geometry_id + "-vertices",
                "offset": "0"})
            next_offset = 1
            if has_normals:
                ET.SubElement(triangles, _tag("input"), {
                    "semantic": "NORMAL", "source": "#" + mesh.geometry_id + "-normals",
                    "offset": str(next_offset)})
                next_offset += 1
            for set_id, source_id in valid_uv.items():
                ET.SubElement(triangles, _tag("input"), {
                    "semantic": "TEXCOORD", "source": "#" + source_id,
                    "offset": str(next_offset), "set": str(set_id)})
                next_offset += 1
            packed = []
            for tri in primitive_group:
                for render_index in tri:
                    packed.append(mesh.render_position_indices[render_index])
                    if has_normals:
                        packed.append(render_index)
                    for _set_id in valid_uv:
                        packed.append(render_index)
            ET.SubElement(triangles, _tag("p")).text = " ".join(map(str, packed))
    material_ids = _append_material_libraries(root, meshes, material_texture_uris or {})
    ET.SubElement(root, _tag("scene"))
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def write_collada_geometry(path: str | Path, meshes, *, unit_meter=1.0,
                           up_axis="Z_UP", material_texture_uris=None) -> Path:
    """Write geometry-only COLLADA. Skin controllers require the skin writer."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(serialize_collada_geometry(
        meshes, unit_meter=unit_meter, up_axis=up_axis,
        material_texture_uris=material_texture_uris), encoding="utf-8")
    return target


def _matrix_to_collada_values(matrix):
    if len(matrix) != 16 or not all(isfinite(float(v)) for v in matrix):
        raise ValueError("skin matrices must contain 16 finite values")
    # COLLADA 1.4 writes mathematical column-vector matrices row by row.
    # Our internal representation is already row-major, so preserve order.
    return tuple(float(value) for value in matrix)


def _append_skin_controller(root, skin, position_count):
    from math import isfinite

    if not skin.controller_id or not skin.source_geometry_id:
        raise ValueError("controller_id and source_geometry_id must not be empty")
    if not skin.joints or len(set(skin.joints)) != len(skin.joints):
        raise ValueError("skin joints must be non-empty and unique")
    if len(skin.vertices) != position_count:
        raise ValueError("skin vertex weight count must match geometry POSITION count")
    if not skin.inverse_bind_matrices:
        raise ValueError(
            "inverse bind matrices are required; use the profile-calibrated "
            "skinned-scene writer or provide explicit bind matrices"
        )
    if len(skin.inverse_bind_matrices) != len(skin.joints):
        raise ValueError("inverse bind matrix count must match joint count")
    for joint_name, matrix in zip(skin.joints, skin.inverse_bind_matrices):
        if len(matrix) != 16 or not all(isfinite(float(value)) for value in matrix):
            raise ValueError(f"inverse bind matrix for {joint_name!r} must contain 16 finite values")

    library = next((e for e in root if e.tag == _tag("library_controllers")), None)
    if library is None:
        library = ET.Element(_tag("library_controllers"))
        scene_index = next((i for i, e in enumerate(root) if e.tag == _tag("scene")), len(root))
        root.insert(scene_index, library)
    if any(e.get("id") == skin.controller_id for e in library):
        raise ValueError(f"Duplicate controller id {skin.controller_id!r}")

    controller = ET.SubElement(library, _tag("controller"), {
        "id": skin.controller_id, "name": skin.controller_id})
    node = ET.SubElement(controller, _tag("skin"), {
        "source": "#" + skin.source_geometry_id})
    bind = skin.bind_shape_matrix or (
        1., 0., 0., 0., 0., 1., 0., 0.,
        0., 0., 1., 0., 0., 0., 0., 1.)
    ET.SubElement(node, _tag("bind_shape_matrix")).text = _numbers(
        _matrix_to_collada_values(bind))

    joint_source_id = skin.controller_id + "-joints"
    joint_source = ET.SubElement(node, _tag("source"), {"id": joint_source_id})
    names = ET.SubElement(joint_source, _tag("Name_array"), {
        "id": joint_source_id + "-array", "count": str(len(skin.joints))})
    names.text = " ".join(skin.joints)
    common = ET.SubElement(joint_source, _tag("technique_common"))
    accessor = ET.SubElement(common, _tag("accessor"), {
        "source": "#" + joint_source_id + "-array",
        "count": str(len(skin.joints)), "stride": "1"})
    ET.SubElement(accessor, _tag("param"), {"name": "JOINT", "type": "Name"})

    matrix_source_id = skin.controller_id + "-bindposes"
    matrices = skin.inverse_bind_matrices
    matrix_source = ET.SubElement(node, _tag("source"), {"id": matrix_source_id})
    flat_matrices = [v for matrix in matrices for v in _matrix_to_collada_values(matrix)]
    matrix_array = ET.SubElement(matrix_source, _tag("float_array"), {
        "id": matrix_source_id + "-array", "count": str(len(flat_matrices))})
    matrix_array.text = _numbers(flat_matrices)
    matrix_common = ET.SubElement(matrix_source, _tag("technique_common"))
    matrix_accessor = ET.SubElement(matrix_common, _tag("accessor"), {
        "source": "#" + matrix_source_id + "-array",
        "count": str(len(matrices)), "stride": "16"})
    ET.SubElement(matrix_accessor, _tag("param"), {"name": "TRANSFORM", "type": "float4x4"})

    weight_values = []
    weight_lookup = {}
    packed_vcount, packed_v = [], []
    joint_index = {name: index for index, name in enumerate(skin.joints)}
    for vertex_index, influences in enumerate(skin.vertices):
        if not hasattr(influences, "items"):
            raise ValueError(f"vertex {vertex_index} weights must be a mapping")
        ordered = sorted(influences.items(), key=lambda item: joint_index.get(item[0], len(joint_index)))
        if influences and sum(float(value) for _, value in ordered) <= 0:
            raise ValueError(f"vertex {vertex_index} has no positive total weight")
        packed_vcount.append(len(ordered))
        for joint_name, raw_weight in ordered:
            if joint_name not in joint_index:
                raise ValueError(f"vertex {vertex_index} references undeclared joint {joint_name!r}")
            weight = float(raw_weight)
            if not isfinite(weight) or weight < 0:
                raise ValueError(f"vertex {vertex_index} has invalid weight for {joint_name!r}")
            if weight not in weight_lookup:
                weight_lookup[weight] = len(weight_values)
                weight_values.append(weight)
            packed_v.extend((joint_index[joint_name], weight_lookup[weight]))

    weight_source_id = skin.controller_id + "-weights"
    weight_source = ET.SubElement(node, _tag("source"), {"id": weight_source_id})
    weight_array = ET.SubElement(weight_source, _tag("float_array"), {
        "id": weight_source_id + "-array", "count": str(len(weight_values))})
    weight_array.text = _numbers(weight_values)
    weight_common = ET.SubElement(weight_source, _tag("technique_common"))
    weight_accessor = ET.SubElement(weight_common, _tag("accessor"), {
        "source": "#" + weight_source_id + "-array",
        "count": str(len(weight_values)), "stride": "1"})
    ET.SubElement(weight_accessor, _tag("param"), {"name": "WEIGHT", "type": "float"})

    joints_node = ET.SubElement(node, _tag("joints"))
    ET.SubElement(joints_node, _tag("input"), {
        "semantic": "JOINT", "source": "#" + joint_source_id})
    ET.SubElement(joints_node, _tag("input"), {
        "semantic": "INV_BIND_MATRIX", "source": "#" + matrix_source_id})
    vertex_weights = ET.SubElement(node, _tag("vertex_weights"), {
        "count": str(position_count)})
    ET.SubElement(vertex_weights, _tag("input"), {
        "semantic": "JOINT", "source": "#" + joint_source_id, "offset": "0"})
    ET.SubElement(vertex_weights, _tag("input"), {
        "semantic": "WEIGHT", "source": "#" + weight_source_id, "offset": "1"})
    ET.SubElement(vertex_weights, _tag("vcount")).text = " ".join(map(str, packed_vcount))
    ET.SubElement(vertex_weights, _tag("v")).text = " ".join(map(str, packed_v))


def serialize_collada_skinned_geometry(meshes, skins, *, unit_meter=1.0,
                                       up_axis="Z_UP", material_texture_uris=None) -> str:
    """Serialize geometry plus COLLADA skin controllers.

    This writes controller libraries and their joint/weight tables. It does
    not claim to create a complete visual-scene skeleton or SL Viewer package.
    """
    meshes = tuple(meshes)
    skins = tuple(skins)
    xml = serialize_collada_geometry(meshes, unit_meter=unit_meter, up_axis=up_axis,
                                     material_texture_uris=material_texture_uris)
    root = ET.fromstring(xml)
    mesh_ids = {mesh.geometry_id: mesh for mesh in meshes}
    seen = set()
    for skin in skins:
        if skin.controller_id in seen:
            raise ValueError(f"Duplicate controller id {skin.controller_id!r}")
        seen.add(skin.controller_id)
        mesh = mesh_ids.get(skin.source_geometry_id)
        if mesh is None:
            raise ValueError(f"Controller {skin.controller_id} references missing geometry {skin.source_geometry_id}")
        _append_skin_controller(root, skin, len(mesh.positions))
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def write_collada_skinned_geometry(path: str | Path, meshes, skins, *,
                                   unit_meter=1.0, up_axis="Z_UP",
                                   material_texture_uris=None) -> Path:
    """Write geometry and skin-controller libraries without a visual scene."""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(serialize_collada_skinned_geometry(
        meshes, skins, unit_meter=unit_meter, up_axis=up_axis,
        material_texture_uris=material_texture_uris), encoding="utf-8")
    return target


def split_skinned_mesh_by_joint_palette(mesh, skin, max_bones: int):
    """Split triangles into deterministic chunks constrained by joint palette."""
    from dataclasses import replace
    if max_bones < 1:
        raise ValueError("max_bones must be positive")
    if skin.source_geometry_id != mesh.geometry_id:
        raise ValueError("skin source geometry does not match mesh")
    if len(skin.vertices) != len(mesh.positions):
        raise ValueError("skin weights must match geometric vertex count")
    if len(mesh.render_triangles) != len(mesh.triangles):
        raise ValueError("render and geometric triangle counts must match")
    joint_order = {name: i for i, name in enumerate(skin.joints)}
    required = []
    for tri in mesh.triangles:
        used = set()
        for vertex in tri:
            if vertex < 0 or vertex >= len(skin.vertices):
                raise ValueError("triangle references an out-of-range skin vertex")
            weights = skin.vertices[vertex]
            unknown = set(weights) - set(joint_order)
            if unknown:
                raise ValueError(f"skin vertex references undeclared joints: {sorted(unknown)}")
            used.update(name for name, weight in weights.items() if float(weight) > 0)
        if len(used) > max_bones:
            raise ValueError(f"triangle requires {len(used)} joints, exceeding palette limit {max_bones}")
        required.append(used)
    groups, current, palette = [], [], set()
    for i, names in enumerate(required):
        if current and len(palette | names) > max_bones:
            groups.append(current)
            current, palette = [], set()
        current.append(i)
        palette.update(names)
    if current:
        groups.append(current)
    result = []
    for chunk_index, indices in enumerate(groups):
        geom_old, geom_map, render_old, render_map = [], {}, [], {}
        gtris, rtris = [], []
        for ti in indices:
            gt, rt = [], []
            for old in mesh.triangles[ti]:
                if old not in geom_map:
                    geom_map[old] = len(geom_old); geom_old.append(old)
                gt.append(geom_map[old])
            for old in mesh.render_triangles[ti]:
                if old not in render_map:
                    render_map[old] = len(render_old); render_old.append(old)
                rt.append(render_map[old])
            gtris.append(tuple(gt)); rtris.append(tuple(rt))
        used_joints = set().union(*(required[i] for i in indices))
        names = tuple(name for name in skin.joints if name in used_joints)
        chunk_id = f"{mesh.geometry_id}-part{chunk_index:03d}"
        new_mesh = replace(
            mesh, geometry_id=chunk_id,
            positions=tuple(mesh.positions[i] for i in geom_old),
            triangles=tuple(gtris),
            render_positions=tuple(mesh.render_positions[i] for i in render_old),
            render_triangles=tuple(rtris),
            render_position_indices=tuple(geom_map[mesh.render_position_indices[i]] for i in render_old),
            render_normals=tuple(mesh.render_normals[i] for i in render_old),
            texcoords=tuple((sid, src, tuple(records[i] for i in geom_old))
                            for sid, src, records in mesh.texcoords),
            render_texcoords=tuple((sid, tuple(records[i] for i in render_old))
                                   for sid, records in mesh.render_texcoords))
        new_skin = replace(
            skin, controller_id=f"{skin.controller_id}-part{chunk_index:03d}",
            source_geometry_id=chunk_id, joints=names,
            vertices=tuple({n: float(w) for n, w in skin.vertices[i].items()
                            if n in used_joints and float(w) > 0} for i in geom_old),
            inverse_bind_matrices=tuple(skin.inverse_bind_matrices[joint_order[n]]
                                        for n in names) if skin.inverse_bind_matrices else ())
        result.append((new_mesh, new_skin))
    return tuple(result)


def serialize_collada_skinned_geometry_with_palette(meshes, skins, *, max_bones,
                                                     unit_meter=1.0, up_axis="Z_UP",
                                                     material_texture_uris=None):
    """Serialize skinned geometry after splitting to a maximum joint palette."""
    meshes, skins = tuple(meshes), tuple(skins)
    by_id = {mesh.geometry_id: mesh for mesh in meshes}
    if len(by_id) != len(meshes):
        raise ValueError("geometry ids must be unique")
    split_meshes, split_skins = [], []
    for skin in skins:
        mesh = by_id.get(skin.source_geometry_id)
        if mesh is None:
            raise ValueError(f"Controller {skin.controller_id} references missing geometry")
        for part_mesh, part_skin in split_skinned_mesh_by_joint_palette(mesh, skin, max_bones):
            split_meshes.append(part_mesh); split_skins.append(part_skin)
    return serialize_collada_skinned_geometry(
        split_meshes, split_skins, unit_meter=unit_meter, up_axis=up_axis,
        material_texture_uris=material_texture_uris)


def serialize_collada_skinned_scene(meshes, skins, profile, joint_local_matrices=None, *,
                                    unit_meter=1.0, up_axis="Z_UP",
                                    max_bones=None, visual_scene_id="SLScene",
                                    material_texture_uris=None):
    """Write a skinned COLLADA scene with a profile-derived joint hierarchy.

    If matrices are omitted, derive them from the pinned Viewer skeleton
    position/rotation/scale metadata using the Viewer transform convention.
    Callers may still supply calibrated matrices from a real avatar DAE.
    """
    meshes, skins = tuple(meshes), tuple(skins)
    # Resolve bind transforms before writing controllers: identity inverse-bind
    # fallbacks are invalid for a translated or rotated avatar skeleton.
    from dataclasses import replace
    from core.skeleton.transforms import profile_inverse_bind_matrices, profile_joint_local_matrices
    used_for_bind = {name for skin in skins for name in skin.joints}
    if joint_local_matrices is None:
        if up_axis != "Z_UP":
            raise ValueError(
                "profile-derived SL joint matrices require up_axis='Z_UP'; "
                "supply calibrated matrices for other COLLADA axes"
            )
        joint_local_matrices = profile_joint_local_matrices(profile, used_for_bind)
    normalized_skins = []
    for skin in skins:
        if skin.inverse_bind_matrices:
            normalized_skins.append(skin)
        else:
            normalized_skins.append(replace(
                skin,
                inverse_bind_matrices=profile_inverse_bind_matrices(
                    profile, skin.joints, joint_local_matrices
                ),
            ))
    skins = tuple(normalized_skins)
    if max_bones is not None and max_bones < 1:
        raise ValueError("max_bones must be positive when supplied")
    limit = profile.max_bones_per_mesh if max_bones is None else max_bones
    if limit:
        xml = serialize_collada_skinned_geometry_with_palette(
            meshes, skins, max_bones=limit, unit_meter=unit_meter, up_axis=up_axis,
            material_texture_uris=material_texture_uris)
        root = ET.fromstring(xml)
        # Recover the exact split geometry/controller IDs from serialized data.
        split_geometry_ids = {
            e.get("id") for e in root.iter() if e.tag == _tag("geometry")
        }
        split_controller_ids = {
            e.get("id") for e in root.iter() if e.tag == _tag("controller")
        }
        controller_pairs = []
        for controller_id in sorted(split_controller_ids):
            skin_node = next(e for e in root.iter() if e.tag == _tag("controller")
                             and e.get("id") == controller_id)
            source = next(e for e in skin_node if e.tag == _tag("skin")).get("source", "").lstrip("#")
            controller_pairs.append((controller_id, source))
    else:
        root = ET.fromstring(serialize_collada_skinned_geometry(
            meshes, skins, unit_meter=unit_meter, up_axis=up_axis,
            material_texture_uris=material_texture_uris))
        controller_pairs = [(skin.controller_id, skin.source_geometry_id) for skin in skins]

    bones = tuple(profile.bones)
    bone_by_name = {bone.name: bone for bone in bones}
    if len(bone_by_name) != len(bones):
        raise ValueError("skeleton profile contains duplicate bone names")
    used_names = {name for skin in skins for name in skin.joints}
    unknown = used_names - set(bone_by_name)
    if unknown:
        raise ValueError(f"skin references joints absent from profile: {sorted(unknown)}")
    if joint_local_matrices is None:
        if up_axis != "Z_UP":
            raise ValueError(
                "profile-derived SL joint matrices require up_axis='Z_UP'; "
                "supply calibrated matrices for other COLLADA axes"
            )
        from core.skeleton.transforms import profile_joint_local_matrices
        joint_local_matrices = profile_joint_local_matrices(profile, used_names)
    missing_matrices = used_names - set(joint_local_matrices)
    if missing_matrices:
        raise ValueError(f"missing explicit local bind matrices: {sorted(missing_matrices)}")
    for name in used_names:
        _matrix_to_collada_values(joint_local_matrices[name])

    # Include ancestors so every weighted joint remains connected to the root.
    included = set()
    for name in used_names:
        current = name
        while current:
            if current in included:
                break
            included.add(current)
            parent_name = bone_by_name[current].parent
            if parent_name and parent_name not in bone_by_name:
                raise ValueError(f"bone {current} has unknown parent {parent_name}")
            current = parent_name
    missing_bind = included - set(joint_local_matrices)
    if missing_bind:
        raise ValueError(
            f"missing explicit local bind matrices for joints/ancestors: {sorted(missing_bind)}")
    for name in included:
        _matrix_to_collada_values(joint_local_matrices[name])
    children = {name: [] for name in included}
    roots = []
    for name in included:
        parent_name = bone_by_name[name].parent
        if parent_name in included:
            children[parent_name].append(name)
        else:
            roots.append(name)
    for values in children.values():
        values.sort()
    roots.sort()

    material_ids = {e.get("name"): e.get("id") for e in root.iter() if e.tag == _tag("material")}
    library = ET.SubElement(root, _tag("library_visual_scenes"))
    visual_scene = ET.SubElement(library, _tag("visual_scene"), {
        "id": visual_scene_id, "name": visual_scene_id})

    def append_joint(parent_element, name):
        bone = bone_by_name[name]
        node = ET.SubElement(parent_element, _tag("node"), {
            "id": name, "sid": name, "name": name, "type": "JOINT"})
        ET.SubElement(node, _tag("matrix")).text = _numbers(
            _matrix_to_collada_values(joint_local_matrices[name]))
        for child in children[name]:
            append_joint(node, child)
        return node

    for root_name in roots:
        append_joint(visual_scene, root_name)

    # Mesh instances are placed at identity; their bind-space coordinates are
    # already expressed in the same asset coordinate system as the joint rig.
    for controller_id, _geometry_id in controller_pairs:
        instance_node = ET.SubElement(visual_scene, _tag("node"), {
            "id": controller_id + "-instance", "name": controller_id + "-instance"})
        instance = ET.SubElement(instance_node, _tag("instance_controller"), {
            "url": "#" + controller_id})
        for root_name in roots:
            ET.SubElement(instance, _tag("skeleton")).text = "#" + root_name
        source_mesh = next((m for m in meshes if m.geometry_id == _geometry_id), None)
        if source_mesh is None:
            source_mesh = next((m for m in meshes if _geometry_id.startswith(m.geometry_id + "-part")), None)
        if source_mesh is not None:
            _bind_mesh_material(instance, source_mesh, material_ids)

    scene = next((e for e in root if e.tag == _tag("scene")), None)
    if scene is None:
        scene = ET.SubElement(root, _tag("scene"))
    ET.SubElement(scene, _tag("instance_visual_scene"), {
        "url": "#" + visual_scene_id})
    return ET.tostring(root, encoding="unicode", xml_declaration=True)


def write_collada_skinned_scene(path: str | Path, meshes, skins, profile,
                                joint_local_matrices=None, **kwargs) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(serialize_collada_skinned_scene(
        meshes, skins, profile, joint_local_matrices, **kwargs), encoding="utf-8")
    return target
