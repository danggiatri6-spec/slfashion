"""Portable PBR texture manifests and deterministic texture packaging.

Texture files remain separate from mesh geometry. This module validates a
relocatable sidecar bundle; COLLADA material binding is a separate export step.
"""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import math
from numbers import Integral
from pathlib import Path, PurePosixPath
import shutil
from typing import Iterable

MATERIAL_TEXTURE_ROLES = {
    "base_color": ("sRGB", "Diffuse/albedo color"),
    "normal": ("linear", "Tangent-space normal map"),
    "roughness": ("linear", "Surface roughness"),
    "metallic": ("linear", "Metalness"),
    "alpha": ("linear", "Opacity/alpha mask"),
    "emissive": ("sRGB", "Emissive color"),
    "specular": ("linear", "Specular strength/color"),
}
SUPPORTED_TEXTURE_SUFFIXES = {
    ".png", ".jpg", ".jpeg", ".tga", ".webp", ".bmp", ".tif", ".tiff",
}


@dataclass(frozen=True)
class TextureMap:
    role: str
    path: str | Path
    uv_set: int = 0
    color_space: str | None = None


@dataclass(frozen=True)
class GarmentMaterial:
    name: str
    textures: tuple[TextureMap, ...] = ()
    base_color_factor: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)
    metallic_factor: float = 0.0
    roughness_factor: float = 1.0
    double_sided: bool = False


def _factor(value, label: str) -> float:
    try:
        result = float(value)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError(f"{label} must be a finite number in [0, 1]") from exc
    if not math.isfinite(result) or not 0.0 <= result <= 1.0:
        raise ValueError(f"{label} must be a finite number in [0, 1]")
    return result


def validate_materials(materials: Iterable[GarmentMaterial]) -> tuple[GarmentMaterial, ...]:
    materials = tuple(materials)
    names = set()
    for material in materials:
        if not isinstance(material, GarmentMaterial):
            raise TypeError("materials must contain GarmentMaterial values")
        if not isinstance(material.name, str) or not material.name.strip():
            raise ValueError("material name must not be empty")
        name = material.name.strip()
        folded_name = name.casefold()
        if folded_name in names:
            raise ValueError(f"duplicate material name {name!r}")
        names.add(folded_name)
        if len(material.base_color_factor) != 4:
            raise ValueError(f"material {name!r} base_color_factor must be four values in [0, 1]")
        for value in material.base_color_factor:
            _factor(value, f"material {name!r} base_color_factor")
        _factor(material.metallic_factor, f"material {name!r} metallic_factor")
        _factor(material.roughness_factor, f"material {name!r} roughness_factor")
        if not isinstance(material.double_sided, bool):
            raise ValueError(f"material {name!r} double_sided must be boolean")
        roles = set()
        for texture in material.textures:
            if not isinstance(texture, TextureMap):
                raise TypeError(f"material {name!r} textures must contain TextureMap values")
            if texture.role not in MATERIAL_TEXTURE_ROLES:
                raise ValueError(f"unsupported texture role {texture.role!r}")
            if texture.role in roles:
                raise ValueError(f"material {name!r} has duplicate {texture.role!r} textures")
            roles.add(texture.role)
            if isinstance(texture.uv_set, bool) or not isinstance(texture.uv_set, Integral) or texture.uv_set < 0:
                raise ValueError("texture uv_set must be a non-negative integer")
            expected_space = MATERIAL_TEXTURE_ROLES[texture.role][0]
            if texture.color_space and texture.color_space not in {"sRGB", "linear"}:
                raise ValueError(f"invalid color space {texture.color_space!r}")
            if texture.color_space and texture.color_space != expected_space:
                raise ValueError(
                    f"{texture.role} textures should use {expected_space}, not {texture.color_space}"
                )
    return materials


def _safe_texture_path(bundle_root: Path, uri_value: object) -> tuple[str, Path]:
    if not isinstance(uri_value, str) or not uri_value.strip():
        raise ValueError("Texture URI must be a non-empty relative POSIX path")
    if "\\" in uri_value or ":" in uri_value or "?" in uri_value or "#" in uri_value:
        raise ValueError(f"Unsafe texture URI {uri_value!r}")
    uri = PurePosixPath(uri_value)
    if uri.is_absolute() or any(part in {"", ".", ".."} for part in uri.parts):
        raise ValueError(f"Unsafe texture URI {uri_value!r}")
    root = bundle_root.resolve()
    resolved = (root / Path(*uri.parts)).resolve()
    if root not in resolved.parents:
        raise ValueError(f"Texture URI escapes material bundle: {uri_value!r}")
    return uri.as_posix(), resolved


def export_material_bundle(materials: Iterable[GarmentMaterial], output_dir: str | Path) -> Path:
    """Copy textures and write a portable material_manifest.json sidecar.

    All source paths are checked before the output directory is modified.
    Same-named files with different content receive stable content-hash suffixes.
    """
    materials = validate_materials(materials)
    output = Path(output_dir)
    sources: dict[Path, str] = {}
    used_names: dict[str, str] = {}
    for material in materials:
        for texture in material.textures:
            source = Path(texture.path).expanduser().resolve()
            if not source.is_file():
                raise FileNotFoundError(f"Texture for {material.name}/{texture.role} not found: {source}")
            if source.suffix.lower() not in SUPPORTED_TEXTURE_SUFFIXES:
                raise ValueError(f"Unsupported texture image format: {source.suffix}")
            sources[source] = source.name

    texture_dir = output / "textures"
    output.mkdir(parents=True, exist_ok=True)
    texture_dir.mkdir(parents=True, exist_ok=True)
    copied: dict[Path, str] = {}
    for source in sorted(sources, key=lambda item: (item.name.casefold(), str(item))):
        filename = sources[source]
        previous_digest = used_names.get(filename.casefold())
        if previous_digest is not None:
            digest = hashlib.sha256(source.read_bytes()).hexdigest()[:10]
            filename = f"{source.stem}_{digest}{source.suffix.lower()}"
            if filename.casefold() in used_names and used_names[filename.casefold()] != digest:
                raise ValueError(f"Texture filename collision for {source.name!r}")
        else:
            digest = hashlib.sha256(source.read_bytes()).hexdigest()[:10]
        used_names[filename.casefold()] = digest
        destination = texture_dir / filename
        if destination.exists() and destination.read_bytes() != source.read_bytes():
            raise FileExistsError(f"Refusing to overwrite a different texture: {destination}")
        if not destination.exists():
            shutil.copy2(source, destination)
        copied[source] = f"textures/{filename}"

    records = []
    for material in materials:
        texture_records = {}
        for texture in material.textures:
            source = Path(texture.path).expanduser().resolve()
            expected_space, description = MATERIAL_TEXTURE_ROLES[texture.role]
            texture_records[texture.role] = {
                "uri": copied[source],
                "uv_set": int(texture.uv_set),
                "color_space": texture.color_space or expected_space,
                "description": description,
            }
        records.append({
            "name": material.name.strip(),
            "base_color_factor": [float(v) for v in material.base_color_factor],
            "metallic_factor": float(material.metallic_factor),
            "roughness_factor": float(material.roughness_factor),
            "double_sided": material.double_sided,
            "textures": texture_records,
        })
    manifest = {
        "schema_version": 1,
        "coordinate_note": "Texture UV coordinates are stored on the mesh; each map references a UV set index.",
        "materials": records,
    }
    target = output / "material_manifest.json"
    target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return target


def load_material_manifest(path: str | Path) -> dict:
    """Read and validate manifest fields and every referenced bundle texture."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("schema_version") != 1 or not isinstance(data.get("materials"), list):
        raise ValueError("Unsupported or malformed material manifest")

    parsed_materials = []
    for record in data["materials"]:
        if not isinstance(record, dict):
            raise ValueError("Material record must be an object")
        texture_records = record.get("textures", {})
        if not isinstance(texture_records, dict):
            raise ValueError("Material textures must be an object")
        texture_maps = []
        for role, texture in texture_records.items():
            if role not in MATERIAL_TEXTURE_ROLES:
                raise ValueError(f"Unknown texture role {role!r}")
            if not isinstance(texture, dict):
                raise ValueError(f"Texture record for {role!r} must be an object")
            _uri, resolved = _safe_texture_path(path.parent, texture.get("uri"))
            if not resolved.is_file():
                raise FileNotFoundError(f"Material texture is missing: {resolved}")
            uv_set = texture.get("uv_set", 0)
            if isinstance(uv_set, bool) or not isinstance(uv_set, int) or uv_set < 0:
                raise ValueError(f"Texture {role!r} uv_set must be a non-negative integer")
            texture_maps.append(TextureMap(
                role=role, path=resolved, uv_set=uv_set,
                color_space=texture.get("color_space"),
            ))
        parsed_materials.append(GarmentMaterial(
            name=record.get("name"),
            textures=tuple(texture_maps),
            base_color_factor=tuple(record.get("base_color_factor", (1, 1, 1, 1))),
            metallic_factor=record.get("metallic_factor", 0.0),
            roughness_factor=record.get("roughness_factor", 1.0),
            double_sided=record.get("double_sided", False),
        ))
    validate_materials(parsed_materials)
    return data
