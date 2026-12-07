"""End-to-end COLLADA avatar scene importer.

This layer joins geometry, skin controllers, visual-scene instances and node
transforms. Source-space matrices are retained; SL-space matrices are exposed
as derived values at the import boundary.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import cos, isfinite, radians, sin
from pathlib import Path

from core.xml_safe import parse_xml_file
from core.export.collada_coordinates import collada_matrix_to_sl
from core.export.collada_mesh import ColladaMesh, parse_collada_meshes
from core.export.collada_skin import ColladaSkin, parse_collada_skins, validate_skin_geometry_links


IDENTITY = (1.0, 0.0, 0.0, 0.0,
            0.0, 1.0, 0.0, 0.0,
            0.0, 0.0, 1.0, 0.0,
            0.0, 0.0, 0.0, 1.0)


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _children(node, name: str):
    return [child for child in node if _local(child.tag) == name]


def _mul(a, b):
    return tuple(sum(a[r * 4 + k] * b[k * 4 + c] for k in range(4))
                 for r in range(4) for c in range(4))


def _matrix(values, label: str):
    if len(values) != 16 or not all(isfinite(v) for v in values):
        raise ValueError(f"{label} must contain 16 finite values")
    # COLLADA 1.4 writes matrices row-by-row; internal storage uses the same
    # row-major layout with column-vector mathematics.
    return tuple(float(value) for value in values)


def _translation(x, y, z):
    return (1., 0., 0., x, 0., 1., 0., y,
            0., 0., 1., z, 0., 0., 0., 1.)


def _scale(x, y, z):
    return (x, 0., 0., 0., 0., y, 0., 0.,
            0., 0., z, 0., 0., 0., 0., 1.)


def _rotation(x, y, z, angle_degrees):
    length = (x*x + y*y + z*z) ** 0.5
    if length <= 1e-15:
        raise ValueError("COLLADA rotate axis must be non-zero")
    x, y, z = x/length, y/length, z/length
    a = radians(angle_degrees)
    c, s, t = cos(a), sin(a), 1.0-c
    return (
        t*x*x+c, t*x*y-s*z, t*x*z+s*y, 0.,
        t*x*y+s*z, t*y*y+c, t*y*z-s*x, 0.,
        t*x*z-s*y, t*y*z+s*x, t*z*z+c, 0.,
        0., 0., 0., 1.,
    )


def _numbers(element, count, label):
    try:
        values = tuple(float(v) for v in (element.text or "").split())
    except ValueError as exc:
        raise ValueError(f"{label} contains invalid numeric data") from exc
    if len(values) != count or not all(isfinite(v) for v in values):
        raise ValueError(f"{label} must contain {count} finite values")
    return values


def _node_local_matrix(node):
    result = IDENTITY
    for transform in node:
        tag = _local(transform.tag)
        if tag == "matrix":
            current = _matrix(_numbers(transform, 16, "node matrix"), "node matrix")
        elif tag == "translate":
            x, y, z = _numbers(transform, 3, "node translate")
            current = _translation(x, y, z)
        elif tag == "scale":
            x, y, z = _numbers(transform, 3, "node scale")
            if min(abs(x), abs(y), abs(z)) <= 1e-15:
                raise ValueError("COLLADA node scale must be non-zero")
            current = _scale(x, y, z)
        elif tag == "rotate":
            x, y, z, angle = _numbers(transform, 4, "node rotate")
            current = _rotation(x, y, z, angle)
        elif tag in {"lookat", "skew"}:
            raise ValueError(f"Unsupported COLLADA node transform <{tag}>")
        else:
            continue
        result = _mul(result, current)
    return result


@dataclass(frozen=True)
class ColladaSceneNode:
    node_id: str | None
    name: str | None
    sid: str | None
    node_type: str | None
    parent_path: tuple[str, ...]
    node_path: tuple[str, ...]
    local_matrix: tuple[float, ...]
    world_matrix: tuple[float, ...]

    def sl_world_matrix(self, *, unit_meter: float, up_axis: str):
        return collada_matrix_to_sl(self.world_matrix, unit_meter=unit_meter,
                                    up_axis=up_axis)


@dataclass(frozen=True)
class ColladaSceneInstance:
    kind: str  # controller | geometry
    target_id: str
    node_path: tuple[str, ...]
    world_matrix: tuple[float, ...]
    skeleton_roots: tuple[str, ...] = ()

    def sl_world_matrix(self, *, unit_meter: float, up_axis: str):
        return collada_matrix_to_sl(self.world_matrix, unit_meter=unit_meter,
                                    up_axis=up_axis)


@dataclass(frozen=True)
class ColladaAvatar:
    meshes: tuple[ColladaMesh, ...]
    skins: tuple[ColladaSkin, ...]
    nodes: tuple[ColladaSceneNode, ...]
    instances: tuple[ColladaSceneInstance, ...]
    unit_meter: float
    up_axis: str
    visual_scene_id: str | None

    @property
    def sl_joint_world_matrices(self):
        """SL-space world matrices for scene nodes typed JOINT."""
        return {
            node.sid or node.node_id or node.name: node.sl_world_matrix(
                unit_meter=self.unit_meter, up_axis=self.up_axis)
            for node in self.nodes
            if node.node_type == "JOINT" and (node.sid or node.node_id or node.name)
        }


def parse_collada_avatar(path: str | Path, profile) -> ColladaAvatar:
    """Parse and link geometry, controllers and the active visual scene.

    Only matrix/translate/rotate/scale node transforms are supported. Unsupported
    transform types fail explicitly rather than silently changing the rig.
    """
    path = Path(path)
    root = parse_xml_file(path)
    ids = {}
    for element in root.iter():
        value = element.get("id")
        if value:
            if value in ids:
                raise ValueError(f"Duplicate COLLADA id {value!r}")
            ids[value] = element

    asset = next((e for e in root if _local(e.tag) == "asset"), None)
    unit_meter, up_axis = 1.0, "Y_UP"
    if asset is not None:
        unit = next(iter(_children(asset, "unit")), None)
        axis = next(iter(_children(asset, "up_axis")), None)
        if unit is not None:
            try:
                unit_meter = float(unit.get("meter", "1"))
            except ValueError as exc:
                raise ValueError("Invalid COLLADA asset unit") from exc
        if axis is not None:
            up_axis = (axis.text or "").strip()
    if not isfinite(unit_meter) or unit_meter <= 0:
        raise ValueError("COLLADA asset unit must be finite and positive")
    if up_axis not in {"X_UP", "Y_UP", "Z_UP"}:
        raise ValueError(f"Unsupported COLLADA up_axis {up_axis!r}")

    meshes = tuple(parse_collada_meshes(path))
    skins = tuple(parse_collada_skins(path, profile))
    validate_skin_geometry_links(meshes, skins)
    geometry_ids = {mesh.geometry_id for mesh in meshes}
    skin_by_id = {skin.controller_id: skin for skin in skins}

    visual_scenes = [e for e in root.iter() if _local(e.tag) == "visual_scene"]
    scene = next((e for e in root.iter() if _local(e.tag) == "scene"), None)
    visual_scene_id = None
    if scene is not None:
        refs = _children(scene, "instance_visual_scene")
        if len(refs) > 1:
            raise ValueError("COLLADA scene must select at most one visual_scene")
        if refs:
            visual_scene_id = (refs[0].get("url") or "").lstrip("#")
            if visual_scene_id not in ids or _local(ids[visual_scene_id].tag) != "visual_scene":
                raise ValueError(f"scene references missing visual_scene {visual_scene_id!r}")
    if visual_scene_id is None and len(visual_scenes) == 1:
        visual_scene_id = visual_scenes[0].get("id")
    if visual_scene_id is None:
        return ColladaAvatar(meshes, skins, (), (), unit_meter, up_axis, None)

    active_scene = ids[visual_scene_id]
    nodes, instances = [], []

    def visit(node, parent_world, parent_path):
        if _local(node.tag) != "node":
            return
        local_matrix = _node_local_matrix(node)
        world = _mul(parent_world, local_matrix)
        token = node.get("id") or node.get("sid") or node.get("name") or f"node_{len(nodes)}"
        node_path = parent_path + (token,)
        nodes.append(ColladaSceneNode(node.get("id"), node.get("name"), node.get("sid"),
                                      node.get("type"), parent_path, node_path, local_matrix, world))
        for child in node:
            tag = _local(child.tag)
            if tag == "instance_controller":
                target = (child.get("url") or "").lstrip("#")
                if target not in skin_by_id:
                    raise ValueError(f"instance_controller references missing/unsupported controller {target!r}")
                skeletons = tuple((e.text or "").strip().lstrip("#")
                                  for e in _children(child, "skeleton"))
                if any(not s for s in skeletons):
                    raise ValueError("instance_controller has an empty skeleton reference")
                for skeleton_id in skeletons:
                    if skeleton_id not in ids or _local(ids[skeleton_id].tag) != "node":
                        raise ValueError(f"instance_controller references missing skeleton node {skeleton_id!r}")
                instances.append(ColladaSceneInstance("controller", target, node_path, world, skeletons))
            elif tag == "instance_geometry":
                target = (child.get("url") or "").lstrip("#")
                if target not in geometry_ids:
                    raise ValueError(f"instance_geometry references missing/unsupported geometry {target!r}")
                instances.append(ColladaSceneInstance("geometry", target, node_path, world))
            elif tag == "node":
                visit(child, world, node_path)
            elif tag == "instance_node":
                target = (child.get("url") or "").lstrip("#")
                raise ValueError(
                    "COLLADA instance_node is not supported yet; "
                    f"cannot safely expand reference {target!r}"
                )
        # Nodes nested through <node> are visited exactly once above.

    for node in _children(active_scene, "node"):
        visit(node, IDENTITY, ())
    # Resolve skin joint names against the active visual-scene hierarchy.
    # A controller may reference multiple skeleton roots; every weighted joint
    # must be contained beneath at least one of those roots.
    node_by_id = {node.node_id: node for node in nodes if node.node_id}
    for instance in instances:
        if instance.kind != "controller":
            continue
        skin = skin_by_id[instance.target_id]
        root_nodes = []
        for root_id in instance.skeleton_roots:
            root_node = node_by_id.get(root_id)
            if root_node is None:
                raise ValueError(
                    f"instance_controller skeleton root {root_id!r} is not in the active visual_scene"
                )
            root_nodes.append(root_node)
        for joint_name in skin.joints:
            candidates = [
                node for node in nodes
                if joint_name in {node.sid, node.name, node.node_id}
                and (not root_nodes or any(
                    node.node_path[:len(root.node_path)] == root.node_path
                    for root in root_nodes
                ))
            ]
            if not candidates:
                raise ValueError(
                    f"Controller {skin.controller_id} joint {joint_name!r} "
                    "cannot be resolved beneath its skeleton root"
                )
            if len(candidates) > 1:
                raise ValueError(
                    f"Controller {skin.controller_id} joint {joint_name!r} "
                    "is ambiguous in the active visual_scene"
                )
    return ColladaAvatar(meshes, skins, tuple(nodes), tuple(instances),
                         unit_meter, up_axis, visual_scene_id)



def avatar_validation_report(avatar: ColladaAvatar) -> dict:
    """Return a deterministic structural report for an imported avatar DAE.

    This report deliberately does not claim bind-pose correctness: checking that
    requires evaluating the mesh/controller/joint transforms in a common space.
    """
    instances_by_controller = {}
    for instance in avatar.instances:
        if instance.kind == "controller":
            instances_by_controller.setdefault(instance.target_id, []).append(instance)
    mesh_by_id = {mesh.geometry_id: mesh for mesh in avatar.meshes}
    controllers = []
    for skin in avatar.skins:
        instances = instances_by_controller.get(skin.controller_id, [])
        mesh = mesh_by_id.get(skin.source_geometry_id)
        controllers.append({
            "controller_id": skin.controller_id,
            "geometry_id": skin.source_geometry_id,
            "vertex_count": len(mesh.positions) if mesh is not None else None,
            "joint_count": len(skin.joints),
            "inverse_bind_matrix_count": len(skin.inverse_bind_matrices),
            "has_bind_shape_matrix": skin.bind_shape_matrix is not None,
            "instance_count": len(instances),
            "skeleton_roots": [root for instance in instances
                               for root in instance.skeleton_roots],
            "weight_issue_count": len(skin.issues),
        })
    return {
        "visual_scene_id": avatar.visual_scene_id,
        "unit_meter": avatar.unit_meter,
        "up_axis": avatar.up_axis,
        "mesh_count": len(avatar.meshes),
        "controller_count": len(avatar.skins),
        "scene_node_count": len(avatar.nodes),
        "joint_node_count": sum(node.node_type == "JOINT" for node in avatar.nodes),
        "instance_count": len(avatar.instances),
        "controllers": controllers,
    }


def _inverse_matrix4(matrix):
    rows = [
        [float(matrix[r * 4 + c]) for c in range(4)] +
        [1.0 if r == c else 0.0 for c in range(4)]
        for r in range(4)
    ]
    for column in range(4):
        pivot = max(range(column, 4), key=lambda row: abs(rows[row][column]))
        if abs(rows[pivot][column]) <= 1e-12:
            raise ValueError("singular 4x4 matrix")
        rows[column], rows[pivot] = rows[pivot], rows[column]
        divisor = rows[column][column]
        rows[column] = [value / divisor for value in rows[column]]
        for row in range(4):
            if row == column:
                continue
            factor = rows[row][column]
            rows[row] = [rows[row][i] - factor * rows[column][i]
                         for i in range(8)]
    return tuple(rows[r][c + 4] for r in range(4) for c in range(4))


def _matrix_delta(a, b):
    return max(abs(float(x) - float(y)) for x, y in zip(a, b))


def _transform_point4(matrix, point):
    x, y, z = map(float, point)
    out = tuple(matrix[r * 4] * x + matrix[r * 4 + 1] * y
                + matrix[r * 4 + 2] * z + matrix[r * 4 + 3]
                for r in range(4))
    if abs(out[3]) <= 1e-12:
        raise ValueError("transformed point has zero homogeneous coordinate")
    return tuple(out[i] / out[3] for i in range(3))


def _bind_candidate_metrics(mesh, skin, joint_products, tolerance):
    if not joint_products:
        return {"matrix_residual": None, "max_vertex_residual": None,
                "passes_tolerance": False}
    reference = joint_products[0][1]
    matrix_residual = max(_matrix_delta(reference, matrix)
                          for _, matrix in joint_products)
    bind_shape = skin.bind_shape_matrix or IDENTITY
    effective = _mul(reference, bind_shape)
    by_name = {name: _mul(matrix, bind_shape) for name, matrix in joint_products}
    max_vertex_residual = 0.0
    for vertex_index, influences in enumerate(skin.vertices):
        positive = [name for name, weight in influences.items() if weight > 0]
        if not positive or vertex_index >= len(mesh.positions):
            continue
        reference_point = _transform_point4(effective, mesh.positions[vertex_index])
        for name in positive:
            point = _transform_point4(by_name[name], mesh.positions[vertex_index])
            error = sum((point[i] - reference_point[i]) ** 2
                        for i in range(3)) ** 0.5
            max_vertex_residual = max(max_vertex_residual, error)
    return {
        "matrix_residual": matrix_residual,
        "max_vertex_residual": max_vertex_residual,
        "passes_tolerance": matrix_residual <= tolerance and max_vertex_residual <= tolerance,
    }


def avatar_bind_pose_report(avatar: ColladaAvatar, *, tolerance: float = 1e-4) -> dict:
    """Measure cross-joint bind consistency in world and skeleton-object spaces.

    COLLADA permits both spaces. This diagnostic deliberately does not assume
    the common bind transform is identity; shared absolute offsets therefore
    require independent calibration and cannot be detected by this test alone.
    """
    if not isfinite(tolerance) or tolerance < 0:
        raise ValueError("tolerance must be finite and non-negative")
    node_by_id = {node.node_id: node for node in avatar.nodes if node.node_id}
    nodes_by_joint = {}
    for node in avatar.nodes:
        for key in dict.fromkeys((node.sid, node.name, node.node_id)):
            if key:
                nodes_by_joint.setdefault(key, []).append(node)
    mesh_by_id = {mesh.geometry_id: mesh for mesh in avatar.meshes}
    skins_by_id = {skin.controller_id: skin for skin in avatar.skins}
    reports = []
    for instance in avatar.instances:
        if instance.kind != "controller":
            continue
        skin = skins_by_id[instance.target_id]
        mesh = mesh_by_id[skin.source_geometry_id]
        base = {
            "controller_id": skin.controller_id,
            "geometry_id": skin.source_geometry_id,
            "instance_node_path": list(instance.node_path),
            "controller_node_world_matrix": list(instance.world_matrix),
            "joint_count": len(skin.joints),
            "vertex_count": len(mesh.positions),
        }
        if not skin.inverse_bind_matrices:
            reports.append({**base, "status": "missing_inverse_bind_matrices"})
            continue
        if len(skin.joints) < 2:
            reports.append({**base, "status": "insufficient_joint_palette_for_consistency_check"})
            continue
        resolved = {}
        for joint_name in skin.joints:
            matches = nodes_by_joint.get(joint_name, [])
            if instance.skeleton_roots:
                root_paths = [node_by_id[root].node_path for root in instance.skeleton_roots
                              if root in node_by_id]
                matches = [node for node in matches if any(
                    node.node_path[:len(path)] == path for path in root_paths)]
            if len(matches) != 1:
                resolved = {}
                break
            resolved[joint_name] = matches[0]
        if len(resolved) != len(skin.joints):
            reports.append({**base, "status": "unresolved_joint_nodes"})
            continue
        world_products = [
            (name, _mul(resolved[name].world_matrix, inverse_bind))
            for name, inverse_bind in zip(skin.joints, skin.inverse_bind_matrices)
        ]
        world_metrics = _bind_candidate_metrics(mesh, skin, world_products, tolerance)
        relative_metrics = None
        root_id = instance.skeleton_roots[0] if len(instance.skeleton_roots) == 1 else None
        if len(instance.skeleton_roots) > 1:
            relative_metrics = {
                "matrix_residual": None, "max_vertex_residual": None,
                "passes_tolerance": False,
                "error": "multiple skeleton roots require per-root space evaluation",
            }
        elif root_id:
            root = node_by_id.get(root_id)
            if root is not None:
                try:
                    inverse_root = _inverse_matrix4(root.world_matrix)
                    relative_products = [
                        (name, _mul(_mul(inverse_root, resolved[name].world_matrix), inverse_bind))
                        for name, inverse_bind in zip(skin.joints, skin.inverse_bind_matrices)
                    ]
                    relative_metrics = _bind_candidate_metrics(
                        mesh, skin, relative_products, tolerance)
                except ValueError:
                    relative_metrics = {
                        "matrix_residual": None, "max_vertex_residual": None,
                        "passes_tolerance": False,
                        "error": "singular skeleton root world matrix",
                    }
        world_pass = world_metrics["passes_tolerance"]
        relative_pass = bool(relative_metrics and relative_metrics["passes_tolerance"])
        if world_pass and relative_pass:
            status = "consistent_in_both_spaces"
        elif world_pass:
            status = "consistent_world_space"
        elif relative_pass:
            status = "consistent_skeleton_object_space"
        else:
            status = "bind_pose_inconsistent"
        reports.append({
            **base,
            "status": status,
            "tolerance": tolerance,
            "world_space": world_metrics,
            "skeleton_object_space": relative_metrics,
            "skeleton_roots": list(instance.skeleton_roots),
        })
    return {
        "tolerance": tolerance,
        "controller_instance_count": len(reports),
        "pass_count": sum(item["status"].startswith("consistent_") for item in reports),
        "fail_count": sum(item["status"] == "bind_pose_inconsistent" for item in reports),
        "inconclusive_count": sum(
            item["status"] in {
                "missing_inverse_bind_matrices",
                "insufficient_joint_palette_for_consistency_check",
                "unresolved_joint_nodes",
            } for item in reports),
        "controllers": reports,
    }
