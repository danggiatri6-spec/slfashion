import json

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


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_material_validation_rejects_non_finite_factors(value):
    with pytest.raises(ValueError, match="finite"):
        validate_materials([GarmentMaterial("bad", metallic_factor=value)])


def test_material_validation_rejects_non_integer_uv_set():
    with pytest.raises(ValueError, match="non-negative integer"):
        validate_materials([GarmentMaterial(
            "bad", (TextureMap("base_color", "unused.png", uv_set=1.5),)
        )])


def test_material_validation_rejects_case_insensitive_duplicate_names():
    with pytest.raises(ValueError, match="duplicate material"):
        validate_materials([GarmentMaterial("Cotton"), GarmentMaterial("cotton")])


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


@pytest.mark.parametrize("uri", [r"..\\secret.png", r"C:\\secret.png", "//server/share/secret.png"])
def test_manifest_rejects_windows_and_network_paths(tmp_path, uri):
    manifest = tmp_path / "material_manifest.json"
    manifest.write_text(json.dumps({
        "schema_version": 1,
        "materials": [{"name": "bad", "textures": {
            "base_color": {"uri": uri}
        }}],
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="Unsafe texture URI"):
        load_material_manifest(manifest)


def test_manifest_rejects_non_finite_factor(tmp_path):
    manifest = tmp_path / "material_manifest.json"
    manifest.write_text(json.dumps({
        "schema_version": 1,
        "materials": [{"name": "bad", "metallic_factor": float("nan"), "textures": {}}],
    }), encoding="utf-8")
    with pytest.raises(ValueError, match="finite"):
        load_material_manifest(manifest)


def test_export_preflights_all_textures_before_creating_output(tmp_path):
    output = tmp_path / "export"
    existing = tmp_path / "valid.png"
    existing.write_bytes(b"image")
    with pytest.raises(FileNotFoundError):
        export_material_bundle([GarmentMaterial("shirt", (
            TextureMap("base_color", existing),
            TextureMap("normal", tmp_path / "missing.png"),
        ))], output)
    assert not output.exists()


def test_export_uses_content_hash_for_colliding_filenames(tmp_path):
    left = tmp_path / "left"
    right = tmp_path / "right"
    left.mkdir()
    right.mkdir()
    a = left / "fabric.png"
    b = right / "fabric.png"
    a.write_bytes(b"first")
    b.write_bytes(b"second")
    manifest = export_material_bundle([
        GarmentMaterial("A", (TextureMap("base_color", a),)),
        GarmentMaterial("B", (TextureMap("base_color", b),)),
    ], tmp_path / "bundle")
    data = load_material_manifest(manifest)
    uris = [m["textures"]["base_color"]["uri"] for m in data["materials"]]
    assert uris[0] != uris[1]
    assert all((manifest.parent / uri).is_file() for uri in uris)
