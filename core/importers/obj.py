"""Wavefront OBJ mesh importer with UV/normal seam preservation.

Supports vertices, texture coordinates, normals, polygon faces and relative
material-library references (geometry/UV only; MTL texture binding is a
separate material-pipeline stage).
"""
from __future__ import annotations

from pathlib import Path
import math

from core.export.collada_mesh import ColladaMesh


def parse_obj_meshes(path: str | Path) -> list[ColladaMesh]:
    """Parse OBJ polygon meshes into render meshes while preserving vt seams."""
    path = Path(path)
    positions = []
    texcoords = []
    normals = []
    groups: dict[str, list[list[tuple[int, int | None, int | None]]]] = {}
    current = path.stem or "obj"
    groups[current] = []

    def resolve(raw: str, length: int, label: str) -> int:
        try:
            index = int(raw)
        except (TypeError, ValueError) as exc:
            raise ValueError(f"{path.name}: invalid {label} index {raw!r}") from exc
        if index == 0:
            raise ValueError(f"{path.name}: OBJ {label} indices are one-based")
        index = index - 1 if index > 0 else length + index
        if index < 0 or index >= length:
            raise ValueError(f"{path.name}: {label} index {raw!r} is out of range")
        return index

    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path.name}: OBJ must be a UTF-8 text file") from exc

    for line_number, raw_line in enumerate(lines, 1):
        line = raw_line.partition("#")[0].strip()
        if not line:
            continue
        fields = line.split()
        command, values = fields[0], fields[1:]
        try:
            if command == "v":
                if len(values) < 3:
                    raise ValueError("vertex needs at least three coordinates")
                point = tuple(float(v) for v in values[:3])
                if not all(math.isfinite(v) for v in point):
                    raise ValueError("vertex contains a non-finite coordinate")
                positions.append(point)
            elif command == "vt":
                if len(values) < 2:
                    raise ValueError("texture coordinate needs at least two values")
                uv = tuple(float(v) for v in values[:3])
                if not all(math.isfinite(v) for v in uv):
                    raise ValueError("texture coordinate contains a non-finite value")
                texcoords.append(uv[:2])
            elif command == "vn":
                if len(values) < 3:
                    raise ValueError("normal needs three coordinates")
                normal = tuple(float(v) for v in values[:3])
                if not all(math.isfinite(v) for v in normal):
                    raise ValueError("normal contains a non-finite value")
                normals.append(normal)
            elif command in {"o", "g"}:
                name = "_".join(values).strip() or f"mesh_{len(groups) + 1}"
                if name not in groups:
                    groups[name] = []
                current = name
            elif command == "f":
                if len(values) < 3:
                    raise ValueError("face needs at least three vertices")
                face = []
                for token in values:
                    parts = token.split("/")
                    vi = resolve(parts[0], len(positions), "vertex")
                    ti = resolve(parts[1], len(texcoords), "texture") if len(parts) > 1 and parts[1] else None
                    ni = resolve(parts[2], len(normals), "normal") if len(parts) > 2 and parts[2] else None
                    face.append((vi, ti, ni))
                groups[current].append(face)
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"{path.name}:{line_number}: {exc}") from exc

    result = []
    for group_name, faces in groups.items():
        if not faces:
            continue
        used_positions = sorted({corner[0] for face in faces for corner in face})
        local_position = {source: index for index, source in enumerate(used_positions)}
        mesh_positions = tuple(positions[index] for index in used_positions)
        render_lookup = {}
        render_positions, render_normals, render_uv = [], [], []
        render_triangles, triangles, position_indices = [], [], []
        for face in faces:
            # OBJ polygons are triangulated as a fan; concave polygons should
            # be triangulated by the authoring tool before export.
            for corner_ids in ((0, i, i + 1) for i in range(1, len(face) - 1)):
                render_tri = []
                geom_tri = []
                for corner_id in corner_ids:
                    vi, ti, ni = face[corner_id]
                    key = (vi, ti, ni)
                    if key not in render_lookup:
                        rid = len(render_positions)
                        render_lookup[key] = rid
                        render_positions.append(positions[vi])
                        render_normals.append(normals[ni] if ni is not None else None)
                        render_uv.append(texcoords[ti] if ti is not None else None)
                        position_indices.append(local_position[vi])
                    render_tri.append(render_lookup[key])
                    geom_tri.append(local_position[vi])
                render_triangles.append(tuple(render_tri))
                triangles.append(tuple(geom_tri))
        has_any_uv = any(value is not None for value in render_uv)
        if has_any_uv and any(value is None for value in render_uv):
            raise ValueError(f"{path.name}: mesh {group_name!r} mixes faces with and without UV coordinates")
        has_any_normals = any(value is not None for value in render_normals)
        if has_any_normals and any(value is None for value in render_normals):
            render_normals = [None] * len(render_normals)
        uv_sets = ((0, tuple(render_uv)),) if has_any_uv else ()
        result.append(ColladaMesh(
            geometry_id=f"{path.stem}-{group_name}".replace(" ", "_"),
            positions=mesh_positions,
            triangles=tuple(triangles),
            render_positions=tuple(render_positions),
            render_triangles=tuple(render_triangles),
            render_position_indices=tuple(position_indices),
            render_normals=tuple(render_normals),
            texcoords=((0, "obj-texcoords", tuple(v for v in texcoords)),) if has_any_uv else (),
            render_texcoords=uv_sets,
            unit_meter=1.0,
            up_axis="Z_UP",
        ))
    if not result:
        raise ValueError(f"{path.name}: no face geometry found in OBJ file")
    return result
