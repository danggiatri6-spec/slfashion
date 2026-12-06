"""COLLADA geometry vertex-count inspection and per-LOD limits."""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ColladaGeometryCount:
    geometry_id: str
    vertex_count: int


@dataclass(frozen=True)
class GeometryLimitIssue:
    geometry_id: str
    code: str
    message: str


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def parse_collada_geometry_vertex_counts(path: str | Path) -> list[ColladaGeometryCount]:
    root = ET.parse(path).getroot()
    result: list[ColladaGeometryCount] = []
    for geometry in (e for e in root.iter() if _local(e.tag) == "geometry"):
        mesh = next((e for e in geometry if _local(e.tag) == "mesh"), None)
        if mesh is None:
            continue
        sources = {e.get("id"): e for e in mesh if _local(e.tag) == "source" and e.get("id")}
        vertices = next((e for e in mesh if _local(e.tag) == "vertices"), None)
        if vertices is None:
            raise ValueError(f"Geometry {geometry.get('id')} has no <vertices> element")
        position = next((e for e in vertices if _local(e.tag) == "input" and e.get("semantic") == "POSITION"), None)
        if position is None:
            raise ValueError(f"Geometry {geometry.get('id')} has no POSITION input")
        source_id = (position.get("source") or "").lstrip("#")
        source = sources.get(source_id)
        if source is None:
            raise ValueError(f"Geometry {geometry.get('id')} references missing POSITION source")
        accessor = next((e for e in source.iter() if _local(e.tag) == "accessor"), None)
        if accessor is None or accessor.get("count") is None:
            raise ValueError(f"Geometry {geometry.get('id')} POSITION source has no accessor count")
        count = int(accessor.get("count", "0"))
        if count < 0:
            raise ValueError(f"Geometry {geometry.get('id')} has negative vertex count")
        result.append(ColladaGeometryCount(geometry.get("id", ""), count))
    return result


def validate_lod_vertex_counts(
    geometries: list[ColladaGeometryCount], *, max_vertices_per_lod: int = 65536
) -> list[GeometryLimitIssue]:
    if max_vertices_per_lod < 1:
        raise ValueError("max_vertices_per_lod must be >= 1")
    return [
        GeometryLimitIssue(
            geometry.geometry_id, "lod_vertex_limit",
            f"LOD has {geometry.vertex_count} vertices; limit is {max_vertices_per_lod}",
        )
        for geometry in geometries
        if geometry.vertex_count > max_vertices_per_lod
    ]
