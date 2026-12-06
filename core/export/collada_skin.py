"""COLLADA skin-controller reader (stdlib only).

Matrix convention: public matrices are row-major 4x4 tuples acting on column
vectors. COLLADA float_array matrix records are column-major and are converted
at the import boundary.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping

from core.rigging.weights import WeightIssue, validate_mesh_weights
from core.skeleton.models import SkeletonProfile

IDENTITY_MATRIX = (1.0, 0.0, 0.0, 0.0,
                   0.0, 1.0, 0.0, 0.0,
                   0.0, 0.0, 1.0, 0.0,
                   0.0, 0.0, 0.0, 1.0)


@dataclass(frozen=True)
class ColladaSkin:
    controller_id: str
    joints: tuple[str, ...]
    vertices: tuple[Mapping[str, float], ...]
    bind_shape_matrix: tuple[float, ...] | None
    issues: tuple[WeightIssue, ...] = ()
    inverse_bind_matrices: tuple[tuple[float, ...], ...] = ()


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _children(element: ET.Element, name: str) -> list[ET.Element]:
    return [child for child in element if _local(child.tag) == name]


def _one(element: ET.Element, name: str) -> ET.Element:
    found = _children(element, name)
    if not found:
        raise ValueError(f"Missing COLLADA <{name}> element")
    return found[0]


def _source_records(source: ET.Element) -> tuple[list[tuple[str, ...]] | list[tuple[float, ...]], int]:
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
    count = int(accessor.get("count", str(max(0, (len(values) - offset) // stride)))) if accessor is not None else len(values)
    if stride < 1 or offset < 0 or count < 0 or offset + count * stride > len(values):
        raise ValueError(f"Invalid accessor bounds in source {source.get('id')}")
    records = [tuple(values[offset + i * stride: offset + (i + 1) * stride]) for i in range(count)]
    return records, stride


def _source_values(source: ET.Element) -> tuple[list[str] | list[float], int, int]:
    records, stride = _source_records(source)
    values = [record[0] for record in records]
    return values, stride, len(records)


def _collada_matrix_to_row_major(values: tuple[float, ...]) -> tuple[float, ...]:
    if len(values) != 16:
        raise ValueError("COLLADA matrix accessor records must contain 16 values")
    return tuple(values[r + 4 * c] for r in range(4) for c in range(4))


def parse_collada_skins(path: str | Path, profile: SkeletonProfile) -> list[ColladaSkin]:
    root = ET.parse(path).getroot()
    skins: list[ColladaSkin] = []
    for controller in (e for e in root.iter() if _local(e.tag) == "controller"):
        skin_nodes = _children(controller, "skin")
        if not skin_nodes:
            continue
        skin = skin_nodes[0]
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

        inverse_bind: tuple[tuple[float, ...], ...] = ()
        if matrix_input is not None:
            matrix_source_id = (matrix_input.get("source") or "").lstrip("#")
            if matrix_source_id not in sources:
                raise ValueError(f"Controller {controller.get('id')} references missing INV_BIND_MATRIX source")
            records, matrix_stride = _source_records(sources[matrix_source_id])
            if matrix_stride < 16 or any(len(record) < 16 for record in records):
                raise ValueError("INV_BIND_MATRIX accessor stride must be at least 16")
            if len(records) != len(joints):
                raise ValueError(
                    f"Controller {controller.get('id')} has {len(joints)} joints but {len(records)} inverse bind matrices"
                )
            inverse_bind = tuple(_collada_matrix_to_row_major(tuple(float(v) for v in row[:16])) for row in records)

        declared_limit = profile.max_bones_per_mesh
        issues: list[WeightIssue] = []
        if declared_limit is not None and len(joints) > declared_limit:
            issues.append(WeightIssue("too_many_declared_joints",
                f"controller declares {len(joints)} joints; profile limit is {declared_limit}"))

        vw = _one(skin, "vertex_weights")
        inputs = _children(vw, "input")
        offsets = [int(i.get("offset", "0")) for i in inputs]
        if any(o < 0 for o in offsets):
            raise ValueError("vertex_weights input offsets must be non-negative")
        stride = max(offsets, default=-1) + 1
        joint_offset = next((int(i.get("offset", "0")) for i in inputs if i.get("semantic") == "JOINT"), None)
        weight_input = next((i for i in inputs if i.get("semantic") == "WEIGHT"), None)
        if joint_offset is None or weight_input is None:
            raise ValueError("vertex_weights requires JOINT and WEIGHT inputs")
        weight_offset = int(weight_input.get("offset", "0"))
        weight_source_id = (weight_input.get("source") or "").lstrip("#")
        if weight_source_id not in sources:
            raise ValueError("vertex_weights references missing WEIGHT source")
        weight_values, _, _ = _source_values(sources[weight_source_id])
        vcount = [int(v) for v in (_one(vw, "vcount").text or "").split()]
        indices = [int(v) for v in (_one(vw, "v").text or "").split()]
        if any(n < 0 for n in vcount):
            raise ValueError("vertex_weights vcount cannot contain negative values")
        expected = sum(vcount) * stride
        if len(indices) != expected:
            raise ValueError(f"vertex_weights index count mismatch: expected {expected}, got {len(indices)}")
        vertices: list[dict[str, float]] = []
        cursor = 0
        for vertex_index, count in enumerate(vcount):
            influences: dict[str, float] = {}
            for _ in range(count):
                row = indices[cursor:cursor + stride]
                cursor += stride
                ji, wi = row[joint_offset], row[weight_offset]
                if ji < 0 or ji >= len(joints):
                    raise ValueError(f"vertex {vertex_index}: joint index {ji} out of range")
                if wi < 0 or wi >= len(weight_values):
                    raise ValueError(f"vertex {vertex_index}: weight index {wi} out of range")
                name = joints[ji]
                influences[name] = influences.get(name, 0.0) + float(weight_values[wi])
            vertices.append(influences)
        issues.extend(validate_mesh_weights(vertices, profile))
        bind_shape_nodes = _children(skin, "bind_shape_matrix")
        matrix = tuple(float(v) for v in (bind_shape_nodes[0].text or "").split()) if bind_shape_nodes else None
        if matrix is not None and len(matrix) != 16:
            raise ValueError("bind_shape_matrix must contain 16 values")
        # bind_shape_matrix follows COLLADA's serialized column-major convention too.
        if matrix is not None:
            matrix = _collada_matrix_to_row_major(matrix)
        skins.append(ColladaSkin(controller.get("id", ""), joints, tuple(vertices),
                                  matrix, tuple(issues), inverse_bind))
    return skins
