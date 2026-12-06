"""COLLADA skin-controller reader (stdlib only).

Public matrices are row-major 4x4 tuples acting on column vectors. COLLADA
serializes matrix elements row-by-row for readability while defining column
matrices; conversion at this boundary is intentional.
"""
from __future__ import annotations
from dataclasses import dataclass, replace
from math import isfinite
from pathlib import Path
from typing import Mapping

from core.xml_safe import parse_xml_file
from core.rigging.weights import WeightIssue, validate_mesh_weights
from core.skeleton.models import SkeletonProfile
from .collada_coordinates import collada_matrix_to_sl

IDENTITY_MATRIX = (1.0, 0.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0,
                   0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)

@dataclass(frozen=True)
class ColladaSkin:
    controller_id: str
    source_geometry_id: str
    joints: tuple[str, ...]
    vertices: tuple[Mapping[str, float], ...]
    bind_shape_matrix: tuple[float, ...] | None
    issues: tuple[WeightIssue, ...] = ()
    inverse_bind_matrices: tuple[tuple[float, ...], ...] = ()

def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]

def _children(element, name: str):
    return [child for child in element if _local(child.tag) == name]

def _one(element, name: str):
    found = _children(element, name)
    if not found:
        raise ValueError(f"Missing COLLADA <{name}> element")
    return found[0]

def _source_records(source):
    arrays = [child for child in source if _local(child.tag).endswith("_array")]
    if not arrays:
        raise ValueError(f"Source {source.get('id')} has no array")
    array = arrays[0]
    raw = (array.text or "").split()
    is_names = _local(array.tag) in {"Name_array", "IDREF_array"}
    try:
        values = raw if is_names else [float(v) for v in raw]
    except ValueError as exc:
        raise ValueError(f"Invalid numeric array in source {source.get('id')}") from exc
    accessor = next((e for e in source.iter() if _local(e.tag) == "accessor"), None)
    stride = int(accessor.get("stride", "1")) if accessor is not None else 1
    offset = int(accessor.get("offset", "0")) if accessor is not None else 0
    if stride < 1 or offset < 0:
        raise ValueError(f"Invalid accessor stride/offset in source {source.get('id')}")
    count = int(accessor.get("count", str(max(0, (len(values)-offset)//stride)))) if accessor is not None else len(values)
    if count < 0 or offset + count*stride > len(values):
        raise ValueError(f"Invalid accessor bounds in source {source.get('id')}")
    records = [tuple(values[offset+i*stride:offset+(i+1)*stride]) for i in range(count)]
    if not is_names and any(not isfinite(v) for row in records for v in row):
        raise ValueError(f"Non-finite numeric array in source {source.get('id')}")
    return records, stride

def _source_values(source):
    records, stride = _source_records(source)
    return [record[0] for record in records], stride, len(records)

def _collada_matrix_to_row_major(values):
    if len(values) != 16:
        raise ValueError("COLLADA matrix accessor records must contain 16 values")
    if not all(isfinite(float(v)) for v in values):
        raise ValueError("COLLADA matrix values must be finite")
    # COLLADA 1.4 matrix text is row-major (Khronos spec, matrix element).
    # Internal matrices are row-major and act on column vectors: no transpose.
    return tuple(float(value) for value in values)

def parse_collada_skins(path: str | Path, profile: SkeletonProfile) -> list[ColladaSkin]:
    root = parse_xml_file(path)
    skins = []
    for controller in (e for e in root.iter() if _local(e.tag) == "controller"):
        skin_nodes = _children(controller, "skin")
        if not skin_nodes:
            continue
        skin = skin_nodes[0]
        source_geometry_id=(skin.get("source") or "").lstrip("#")
        sources = {s.get("id"): s for s in _children(skin, "source") if s.get("id")}
        joints_node = _one(skin, "joints")
        joint_inputs = _children(joints_node, "input")
        joint_input = next((i for i in joint_inputs if i.get("semantic") == "JOINT"), None)
        matrix_input = next((i for i in joint_inputs if i.get("semantic") == "INV_BIND_MATRIX"), None)
        if joint_input is None:
            raise ValueError(f"Controller {controller.get('id')} has no JOINT input")
        joint_source_id = (joint_input.get("source") or "").lstrip("#")
        if joint_source_id not in sources:
            raise ValueError(f"Controller {controller.get('id')} references missing JOINT source")
        joint_values, _, _ = _source_values(sources[joint_source_id])
        joints = tuple(str(v) for v in joint_values)
        inverse_bind = ()
        if matrix_input is not None:
            matrix_source_id = (matrix_input.get("source") or "").lstrip("#")
            if matrix_source_id not in sources:
                raise ValueError(f"Controller {controller.get('id')} references missing INV_BIND_MATRIX source")
            records, matrix_stride = _source_records(sources[matrix_source_id])
            if matrix_stride != 16 or any(len(row) != 16 for row in records):
                raise ValueError("INV_BIND_MATRIX accessor stride must be exactly 16")
            if len(records) != len(joints):
                raise ValueError(f"Controller {controller.get('id')} has {len(joints)} joints but {len(records)} inverse bind matrices")
            inverse_bind = tuple(_collada_matrix_to_row_major(tuple(float(v) for v in row)) for row in records)

        issues = []
        if profile.max_bones_per_mesh is not None and len(joints) > profile.max_bones_per_mesh:
            issues.append(WeightIssue("too_many_declared_joints", f"controller declares {len(joints)} joints; profile limit is {profile.max_bones_per_mesh}"))
        vw = _one(skin, "vertex_weights")
        inputs = _children(vw, "input")
        offsets = [int(i.get("offset", "0")) for i in inputs]
        if any(o < 0 for o in offsets):
            raise ValueError("vertex_weights input offsets must be non-negative")
        stride = max(offsets, default=-1)+1
        joint_weight_input = next((i for i in inputs if i.get("semantic") == "JOINT"), None)
        weight_input = next((i for i in inputs if i.get("semantic") == "WEIGHT"), None)
        if joint_weight_input is None or weight_input is None:
            raise ValueError("vertex_weights requires JOINT and WEIGHT inputs")
        vertex_joint_source = (joint_weight_input.get("source") or "").lstrip("#")
        if vertex_joint_source != joint_source_id:
            raise ValueError("vertex_weights JOINT source must match joints JOINT source")
        joint_offset = int(joint_weight_input.get("offset", "0"))
        weight_offset = int(weight_input.get("offset", "0"))
        weight_source_id = (weight_input.get("source") or "").lstrip("#")
        if weight_source_id not in sources:
            raise ValueError("vertex_weights references missing WEIGHT source")
        weight_values, _, _ = _source_values(sources[weight_source_id])
        vcount = [int(v) for v in (_one(vw, "vcount").text or "").split()]
        indices = [int(v) for v in (_one(vw, "v").text or "").split()]
        if any(n < 0 for n in vcount):
            raise ValueError("vertex_weights vcount cannot contain negative values")
        if len(indices) != sum(vcount)*stride:
            raise ValueError(f"vertex_weights index count mismatch: expected {sum(vcount)*stride}, got {len(indices)}")
        vertices, cursor = [], 0
        for vertex_index, count in enumerate(vcount):
            influences = {}
            for _ in range(count):
                row = indices[cursor:cursor+stride]
                cursor += stride
                ji, wi = row[joint_offset], row[weight_offset]
                if ji < 0 or ji >= len(joints):
                    raise ValueError(f"vertex {vertex_index}: joint index {ji} out of range")
                if wi < 0 or wi >= len(weight_values):
                    raise ValueError(f"vertex {vertex_index}: weight index {wi} out of range")
                name = joints[ji]
                influences[name] = influences.get(name, 0.0)+float(weight_values[wi])
            vertices.append(influences)
        issues.extend(validate_mesh_weights(vertices, profile))
        bind_nodes = _children(skin, "bind_shape_matrix")
        matrix = tuple(float(v) for v in (bind_nodes[0].text or "").split()) if bind_nodes else None
        if matrix is not None:
            if len(matrix) != 16 or not all(isfinite(v) for v in matrix):
                raise ValueError("bind_shape_matrix must contain 16 finite values")
            matrix = _collada_matrix_to_row_major(matrix)
        skins.append(ColladaSkin(controller.get("id", ""), source_geometry_id, joints, tuple(vertices), matrix, tuple(issues), inverse_bind))
    return skins


def validate_skin_geometry_links(meshes, skins):
    """Validate controller source references and per-position weight cardinality."""
    by_id={mesh.geometry_id:mesh for mesh in meshes}
    for skin in skins:
        mesh=by_id.get(skin.source_geometry_id)
        if mesh is None:
            raise ValueError(f"Controller {skin.controller_id} references missing geometry {skin.source_geometry_id}")
        if len(skin.vertices)!=len(mesh.positions):
            raise ValueError(f"Controller {skin.controller_id} weighted vertex count does not match geometry {mesh.geometry_id}")
    return True


def collada_skin_to_sl(skin: ColladaSkin, *, unit_meter: float = 1.0,
                       up_axis: str = "Y_UP") -> ColladaSkin:
    """Return a copy with bind matrices expressed in SL Z-up metre space.

    Joint names and weights are invariant under coordinate conversion. The
    caller must convert the corresponding skeleton joint transforms with the
    same basis/unit conversion before evaluating skinning.
    """
    bind_shape = (collada_matrix_to_sl(skin.bind_shape_matrix, unit_meter=unit_meter,
                                       up_axis=up_axis)
                  if skin.bind_shape_matrix is not None else None)
    inverse_bind = tuple(collada_matrix_to_sl(matrix, unit_meter=unit_meter,
                                               up_axis=up_axis)
                         for matrix in skin.inverse_bind_matrices)
    return replace(skin, bind_shape_matrix=bind_shape,
                   inverse_bind_matrices=inverse_bind)
