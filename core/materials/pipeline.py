"""Portable PBR texture manifests and deterministic texture packaging.

This module deliberately keeps texture files separate from mesh geometry.
COLLADA/SL material binding is a later scene-level concern; this package
provides validated, relocatable texture assets for preview and export.
"""
from __future__ import annotations

from dataclasses import dataclass, field
import json
import hashlib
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


def validate_materials(materials: Iterable[GarmentMaterial]) -> tuple[GarmentMaterial, ...]:
    materials = tuple(materials)
    names = set()
    for material in materials:
        name = material.name.strip()
        if not name:
            raise ValueError("material name must not be empty")
        if name in names:
            raise ValueError(f"duplicate material name {name!r}")
        names.add(name)
        if len(material.base_color_factor) != 4 or any(
            not 0.0 <= float(v) <= 1.0 for v in material.base_color_factor
        ):
            raise ValueError(f"material {name!r} base_color_factor must be four values in [0, 1]")
        if not 0.0 <= float(material.metallic_factor) <= 1.0:
            raise ValueError(f"material {name!r} metallic_factor must be in [0, 1]")
        if not 0.0 <= float(material.roughness_factor) <= 1.0:
            raise ValueError(f"material {name!r} roughness_factor must be in [0, 1]")
        roles = set()
        for texture in material.textures:
            if texture.role not in MATERIAL_TEXTURE_ROLES:
                raise ValueError(f"unsupported texture role {texture.role!r}")
            if texture.role in roles:
                raise ValueError(f"material {name!r} has duplicate {texture.role!r} textures")
            roles.add(texture.role)
            if texture.uv_set < 0:
                raise ValueError("texture uv_set must be non-negative")
            expected_space = MATERIAL_TEXTURE_ROLES[texture.role][0]
            if texture.color_space and texture.color_space not in {"sRGB", "linear"}:
                raise ValueError(f"invalid color space {texture.color_space!r}")
            if texture.color_space and texture.color_space != expected_space:
                raise ValueError(
                    f"{texture.role} textures should use {expected_space}, not {texture.color_space}"
                )
    return materials


def export_material_bundle(materials: Iterable[GarmentMaterial], output_dir: str | Path) -> Path:
    """Copy referenced texture images and write material_manifest.json.

    The manifest stores portable paths relative to itself. Source textures are
    never modified. Repeated source files are copied only once per output name.
    """
    materials = validate_materials(materials)
    output = Path(output_dir)
    texture_dir = output / "textures"
    output.mkdir(parents=True, exist_ok=True)
    texture_dir.mkdir(parents=True, exist_ok=True)
    copied: dict[Path, str] = {}
    used_names: dict[str, Path] = {}
    records = []
    for material in materials:
        texture_records = {}
        for texture in material.textures:
            source = Path(texture.path).expanduser().resolve()
            if not source.is_file():
                raise FileNotFoundError(f"Texture for {material.name}/{texture.role} not found: {source}")
            suffix = source.suffix.lower()
            if suffix not in {".png", ".jpg", ".jpeg", ".tga", ".webp", ".bmp", ".tif", ".tiff"}:
                raise ValueError(f"Unsupported texture image format: {source.suffix}")
            if source not in copied:
                filename = source.name
                previous = used_names.get(filename.casefold())
                if previous is not None and previous != source:
                    digest = hashlib.sha256(str(source).encode("utf-8")).hexdigest()[:8]
                    filename = f"{source.stem}_{digest}{suffix}"
                used_names[filename.casefold()] = source
                destination = texture_dir / filename
                shutil.copy2(source, destination)
                copied[source] = f"textures/{filename}"
            expected_space, description = MATERIAL_TEXTURE_ROLES[texture.role]
            texture_records[texture.role] = {
                "uri": copied[source],
                "uv_set": texture.uv_set,
                "color_space": texture.color_space or expected_space,
                "description": description,
            }
        records.append({
            "name": material.name,
            "base_color_factor": list(material.base_color_factor),
            "metallic_factor": float(material.metallic_factor),
            "roughness_factor": float(material.roughness_factor),
            "double_sided": bool(material.double_sided),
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
    """Read and minimally validate a material bundle manifest."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("materials"), list):
        raise ValueError("Unsupported or malformed material manifest")
    for material in data["materials"]:
        for role, texture in material.get("textures", {}).items():
            if role not in MATERIAL_TEXTURE_ROLES:
                raise ValueError(f"Unknown texture role {role!r}")
            uri = PurePosixPath(texture.get("uri", ""))
            if uri.is_absolute() or ".." in uri.parts:
                raise ValueError(f"Unsafe texture URI {str(uri)!r}")
            resolved = (path.parent / Path(*uri.parts)).resolve()
            if path.parent.resolve() not in resolved.parents:
                raise ValueError(f"Texture URI escapes material bundle: {str(uri)!r}")
            if not resolved.is_file():
                raise FileNotFoundError(f"Material texture is missing: {resolved}")
    return data
