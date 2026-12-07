import json
from pathlib import Path

import pytest

from core.materials import (
    GarmentMaterial, TextureMap, export_material_bundle,
    load_material_manifest, validate_materials,
)


def test_material_bundle_copies_maps_and_uses_relative_uris(tmp_path):
    source = tmp_path / "fabric.png"
    source.write_bytes(b"test-image-bytes")
    material = GarmentMaterial(
        name="Cotton",
        textures=(TextureMap("base_color", source), TextureMap("normal", source, uv_set=1)),
        metallic_factor=0.0,
        roughness_factor=0.82,
    )
    manifest_path = export_material_bundle([material], tmp_path / "export")
    data = load_material_manifest(manifest_path)
    textures = data["materials"][0]["textures"]
    assert textures["base_color"]["uri"] == "textures/fabric.png"
    assert textures["base_color"]["color_space"] == "sRGB"
    assert textures["normal"]["uv_set"] == 1
    assert textures["normal"]["color_space"] == "linear"
    assert (manifest_path.parent / textures["base_color"]["uri"]).read_bytes() == source.read_bytes()


def test_material_validation_rejects_duplicate_roles_and_bad_factors(tmp_path):
    with pytest.raises(ValueError, match="duplicate 'base_color'"):
        validate_materials([GarmentMaterial("bad", (
            TextureMap("base_color", tmp_path / "a.png"),
            TextureMap("base_color", tmp_path / "b.png"),
        ))])
    with pytest.raises(ValueError, match="roughness_factor"):
        validate_materials([GarmentMaterial("bad", roughness_factor=2.0)])


def test_manifest_rejects_path_traversal(tmp_path):
    manifest = tmp_path / "material_manifest.json"
    manifest.write_text(json.dumps({
        "schema_version": 1,
        "materials": [{"name": "bad", "textures": {
            "base_color": {"uri": "../secret.png"}
        }}],
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="Unsafe texture URI"):
        load_material_manifest(manifest)


def test_missing_texture_fails_before_manifest_is_written(tmp_path):
    output = tmp_path / "export"
    with pytest.raises(FileNotFoundError):
        export_material_bundle([GarmentMaterial("shirt", (
            TextureMap("base_color", tmp_path / "missing.png"),
        ))], output)
    assert not (output / "material_manifest.json").exists()
