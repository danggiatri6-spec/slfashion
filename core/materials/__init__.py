"""Garment material and texture pipeline."""
from .pipeline import (
    MATERIAL_TEXTURE_ROLES, GarmentMaterial, TextureMap,
    export_material_bundle, load_material_manifest, validate_materials,
)

__all__ = [
    "MATERIAL_TEXTURE_ROLES", "GarmentMaterial", "TextureMap",
    "export_material_bundle", "load_material_manifest", "validate_materials",
]
