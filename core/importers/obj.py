"""Wavefront OBJ importer preserving UV seams and MTL diffuse maps."""
from __future__ import annotations

from pathlib import Path
import math
import shlex

from core.export.collada_mesh import ColladaMesh


def _map_kd_path(values: list[str], mtl_path: Path, line_number: int) -> Path:
    """Read map_Kd options and retain filenames containing spaces."""
    index = 0
    # MTL map options accepted by common exporters. Numeric vector options
    # consume one to three values; scalar options consume one value.
    vector_options = {"-o", "-s", "-t"}
    scalar_options = {"-bm", "-mm", "-blendu", "-blendv", "-cc",
                      "-clamp", "-texres", "-type"}
    while index < len(values) and values[index].startswith("-"):
        option = values[index].lower()
        if option in vector_options:
            index += 1
            consumed = 0
            while index < len(values) and consumed < 3:
                try:
                    float(values[index])
                except ValueError:
                    break
                index += 1
                consumed += 1
            if consumed == 0:
                raise ValueError(f"{mtl_path.name}:{line_number}: {option} requires numeric values")
        elif option in scalar_options:
            if index + 1 >= len(values):
                raise ValueError(f"{mtl_path.name}:{line_number}: {option} requires a value")
            index += 2
        else:
            # Unknown option: fail explicitly rather than accidentally treating
            # its argument as the image filename.
            raise ValueError(f"{mtl_path.name}:{line_number}: unsupported map_Kd option {values[index]!r}")
    filename = " ".join(values[index:]).strip()
    if not filename:
        raise ValueError(f"{mtl_path.name}:{line_number}: map_Kd requires a filename")
    image = (mtl_path.parent / filename).resolve()
    if not image.is_file():
        raise FileNotFoundError(f"{mtl_path.name}:{line_number}: diffuse texture not found: {image}")
    return image


def _parse_mtl(path: Path) -> dict[str, dict]:
    materials: dict[str, dict] = {}
    current = None
    if not path.is_file():
        raise FileNotFoundError(f"OBJ material library not found: {path}")
    try:
        lines = path.read_text(encoding="utf-8-sig").splitlines()
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path.name}: MTL must be UTF-8 text") from exc
    for number, raw in enumerate(lines, 1):
        try:
            fields = shlex.split(raw, comments=True)
        except ValueError as exc:
            raise ValueError(f"{path.name}:{number}: invalid MTL quoting: {exc}") from exc
        if not fields:
            continue
        key, values = fields[0], fields[1:]
        if key == "newmtl":
            if not values:
                raise ValueError(f"{path.name}:{number}: newmtl requires a name")
            current = " ".join(values)
            materials[current] = {"diffuse": (1.0, 1.0, 1.0, 1.0), "map_Kd": None}
        elif current and key == "Kd":
            if len(values) < 3:
                raise ValueError(f"{path.name}:{number}: Kd requires three values")
            try:
                rgb = tuple(float(v) for v in values[:3])
            except ValueError as exc:
                raise ValueError(f"{path.name}:{number}: Kd contains invalid numbers") from exc
            if not all(math.isfinite(v) and 0 <= v <= 1 for v in rgb):
                raise ValueError(f"{path.name}:{number}: Kd values must be finite and in [0, 1]")
            materials[current]["diffuse"] = (*rgb, materials[current]["diffuse"][3])
        elif current and key in {"d", "Tr"}:
            if not values:
                raise ValueError(f"{path.name}:{number}: {key} requires a value")
            try:
                alpha = float(values[0])
            except ValueError as exc:
                raise ValueError(f"{path.name}:{number}: {key} contains an invalid number") from exc
            if not math.isfinite(alpha) or not 0 <= alpha <= 1:
                raise ValueError(f"{path.name}:{number}: alpha must be in [0, 1]")
            if key == "Tr":
                alpha = 1.0 - alpha
            materials[current]["diffuse"] = (*materials[current]["diffuse"][:3], alpha)
        elif current and key == "map_Kd":
            materials[current]["map_Kd"] = _map_kd_path(values, path, number)
    return materials


def _resolve_mtllibs(values: list[str], obj_path: Path, line_number: int) -> list[Path]:
    # A single library name may contain spaces. Prefer the complete remainder
    # when it resolves; otherwise interpret tokens as multiple library names.
    joined = (obj_path.parent / " ".join(values)).resolve()
    if joined.is_file():
        return [joined]
    candidates = [(obj_path.parent / value).resolve() for value in values]
    missing = [candidate for candidate in candidates if not candidate.is_file()]
    if missing:
        raise FileNotFoundError(
            f"{obj_path.name}:{line_number}: material library not found: "
            + ", ".join(str(item) for item in missing)
        )
    return candidates


def parse_obj_meshes(path: str | Path) -> list[ColladaMesh]:
    """Parse OBJ faces, negative indices, groups, UVs, normals and MTL maps."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"OBJ file not found: {path}")
    positions, texcoords, normals = [], [], []
    material_libraries = []
    groups: dict[tuple[str, str | None], list[list[tuple[int, int | None, int | None]]]] = {}
    group_name = path.stem or "obj"
    material_name = None
    current_key = (group_name, material_name)
    groups[current_key] = []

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
        raise ValueError(f"{path.name}: OBJ must be UTF-8 text; binary model files are not supported") from exc

    for line_number, raw_line in enumerate(lines, 1):
        try:
            fields = shlex.split(raw_line, comments=True)
        except ValueError as exc:
            raise ValueError(f"{path.name}:{line_number}: invalid OBJ quoting: {exc}") from exc
        if not fields:
            continue
        command, values = fields[0], fields[1:]
        try:
            if command == "v":
                if len(values) < 3: raise ValueError("vertex needs three coordinates")
                point = tuple(float(v) for v in values[:3])
                if not all(math.isfinite(v) for v in point): raise ValueError("non-finite vertex")
                positions.append(point)
            elif command == "vt":
                if len(values) < 2: raise ValueError("texture coordinate needs two values")
                uv = tuple(float(v) for v in values[:2])
                if not all(math.isfinite(v) for v in uv): raise ValueError("non-finite UV")
                texcoords.append(uv)
            elif command == "vn":
                if len(values) < 3: raise ValueError("normal needs three coordinates")
                normal = tuple(float(v) for v in values[:3])
                if not all(math.isfinite(v) for v in normal): raise ValueError("non-finite normal")
                normals.append(normal)
            elif command == "mtllib":
                if not values: raise ValueError("mtllib requires a filename")
                material_libraries.extend(_resolve_mtllibs(values, path, line_number))
            elif command in {"o", "g"}:
                group_name = " ".join(values).strip() or f"mesh_{len(groups) + 1}"
                current_key = (group_name, material_name)
                groups.setdefault(current_key, [])
            elif command == "usemtl":
                material_name = " ".join(values).strip() or None
                current_key = (group_name, material_name)
                groups.setdefault(current_key, [])
            elif command == "f":
                if len(values) < 3: raise ValueError("face needs at least three vertices")
                face = []
                for token in values:
                    parts = token.split("/")
                    if len(parts) > 3:
                        raise ValueError(f"invalid face corner {token!r}")
                    vi = resolve(parts[0], len(positions), "vertex")
                    ti = resolve(parts[1], len(texcoords), "texture") if len(parts) > 1 and parts[1] else None
                    ni = resolve(parts[2], len(normals), "normal") if len(parts) > 2 and parts[2] else None
                    face.append((vi, ti, ni))
                groups[current_key].append(face)
        except (ValueError, OverflowError) as exc:
            raise ValueError(f"{path.name}:{line_number}: {exc}") from exc

    materials = {}
    for library in material_libraries:
        loaded = _parse_mtl(library)
        duplicate = set(materials) & set(loaded)
        if duplicate:
            raise ValueError(f"Duplicate MTL material names: {', '.join(sorted(duplicate))}")
        materials.update(loaded)

    result = []
    for (name, used_material), faces in groups.items():
        if not faces:
            continue
        used_positions = sorted({corner[0] for face in faces for corner in face})
        local_position = {source: index for index, source in enumerate(used_positions)}
        render_lookup, render_positions, render_normals, render_uv = {}, [], [], []
        render_triangles, triangles, position_indices = [], [], []
        for face in faces:
            for corner_ids in ((0, i, i + 1) for i in range(1, len(face) - 1)):
                rt, gt = [], []
                for corner_id in corner_ids:
                    vi, ti, ni = face[corner_id]
                    key = (vi, ti, ni)
                    if key not in render_lookup:
                        render_lookup[key] = len(render_positions)
                        render_positions.append(positions[vi])
                        render_normals.append(normals[ni] if ni is not None else None)
                        render_uv.append(texcoords[ti] if ti is not None else None)
                        position_indices.append(local_position[vi])
                    rt.append(render_lookup[key])
                    gt.append(local_position[vi])
                render_triangles.append(tuple(rt))
                triangles.append(tuple(gt))
        has_uv = any(v is not None for v in render_uv)
        if has_uv and any(v is None for v in render_uv):
            raise ValueError(f"{path.name}: mesh {name!r} mixes faces with and without UV coordinates")
        if any(v is not None for v in render_normals) and any(v is None for v in render_normals):
            render_normals = [None] * len(render_normals)
        material = materials.get(used_material, {})
        if used_material and not material:
            raise ValueError(f"{path.name}: usemtl references unknown material {used_material!r}")
        result.append(ColladaMesh(
            geometry_id=(f"{path.stem}-{name}" + (f"-{used_material}" if used_material else "")).replace(" ", "_"),
            positions=tuple(positions[i] for i in used_positions),
            triangles=tuple(triangles),
            render_positions=tuple(render_positions),
            render_triangles=tuple(render_triangles),
            render_position_indices=tuple(position_indices),
            render_normals=tuple(render_normals),
            texcoords=((0, "obj-texcoords", tuple(texcoords)),) if has_uv else (),
            render_texcoords=((0, tuple(render_uv)),) if has_uv else (),
            unit_meter=1.0, up_axis="Z_UP",
            material_name=used_material,
            material_diffuse_color=material.get("diffuse", (1.0, 1.0, 1.0, 1.0)),
            material_diffuse_texture=str(material["map_Kd"]) if material.get("map_Kd") else None,
        ))
    if not result:
        raise ValueError(f"{path.name}: no face geometry found in OBJ file")
    return result
