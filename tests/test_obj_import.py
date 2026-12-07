from pathlib import Path

import pytest

from core.importers.dispatch import detect_garment_format, import_garment_file
from core.importers.obj import parse_obj_meshes


def test_obj_import_preserves_uv_seams_and_triangulates_quad(tmp_path: Path):
    path = tmp_path / "shirt.obj"
    path.write_text(
        "o Shirt\n"
        "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
        "vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\n"
        "vn 0 0 1\n"
        "f 1/1/1 2/2/1 3/3/1 4/4/1\n",
        encoding="utf-8",
    )
    meshes = parse_obj_meshes(path)
    assert len(meshes) == 1
    mesh = meshes[0]
    assert len(mesh.render_triangles) == 2
    assert len(mesh.render_positions) == 4
    assert mesh.render_texcoords == ((0, ((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))),)


def test_obj_import_supports_negative_indices_and_groups(tmp_path: Path):
    path = tmp_path / "parts.obj"
    path.write_text(
        "v 0 0 0\nv 1 0 0\nv 0 1 0\n"
        "g sleeve\nf -3 -2 -1\n",
        encoding="utf-8",
    )
    meshes = parse_obj_meshes(path)
    assert len(meshes) == 1
    assert meshes[0].geometry_id.endswith("sleeve")
    assert meshes[0].render_triangles == ((0, 1, 2),)


def test_obj_rejects_xml_and_invalid_face_index_with_clear_error(tmp_path: Path):
    path = tmp_path / "bad.obj"
    path.write_text("<COLLADA/>", encoding="utf-8")
    with pytest.raises(ValueError, match="no face geometry"):
        parse_obj_meshes(path)
    path.write_text("v 0 0 0\nf 1 2 9\n", encoding="utf-8")
    with pytest.raises(ValueError, match="out of range"):
        parse_obj_meshes(path)


def test_obj_import_reads_mtl_diffuse_color_and_texture(tmp_path: Path):
    texture = tmp_path / "fabric.png"
    texture.write_bytes(b"fake-image-data")
    (tmp_path / "shirt.mtl").write_text(
        "newmtl Cotton\nKd 0.2 0.4 0.6\nd 0.8\nmap_Kd fabric.png\n",
        encoding="utf-8",
    )
    path = tmp_path / "shirt.obj"
    path.write_text(
        "mtllib shirt.mtl\no Body\n"
        "v 0 0 0\nv 1 0 0\nv 0 1 0\n"
        "vt 0 0\nvt 1 0\nvt 0 1\n"
        "usemtl Cotton\nf 1/1 2/2 3/3\n",
        encoding="utf-8",
    )
    mesh = parse_obj_meshes(path)[0]
    assert mesh.material_name == "Cotton"
    assert mesh.material_diffuse_color == (0.2, 0.4, 0.6, 0.8)
    assert Path(mesh.material_diffuse_texture) == texture.resolve()


def test_obj_import_rejects_missing_mtl_texture(tmp_path: Path):
    (tmp_path / "bad.mtl").write_text("newmtl Cloth\nmap_Kd missing.png\n", encoding="utf-8")
    path = tmp_path / "bad.obj"
    path.write_text("mtllib bad.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\nusemtl Cloth\nf 1 2 3\n", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="diffuse texture not found"):
        parse_obj_meshes(path)


def test_content_dispatch_does_not_send_obj_text_to_xml_parser(tmp_path: Path):
    # Deliberately misleading extension reproduces the reported XML parse crash.
    path = tmp_path / "shirt.dae"
    path.write_text("o Shirt\nv 0 0 0\nv 1 0 0\nv 0 1 0\nf 1 2 3\n", encoding="utf-8")
    assert detect_garment_format(path) == "obj"
    meshes, detected = import_garment_file(path)
    assert detected == "obj"
    assert len(meshes) == 1


def test_content_dispatch_accepts_collada_even_with_obj_extension(tmp_path: Path):
    path = tmp_path / "renamed.obj"
    path.write_text('<?xml version="1.0"?><COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema"/>', encoding="utf-8")
    assert detect_garment_format(path) == "dae"


def test_obj_mtl_map_kd_supports_options_and_spaces_in_filename(tmp_path: Path):
    texture = tmp_path / "fabric maps" / "cotton diffuse.png"
    texture.parent.mkdir()
    texture.write_bytes(b"image")
    (tmp_path / "shirt.mtl").write_text(
        'newmtl Cotton\nmap_Kd -clamp on -o 0 0 0 "fabric maps/cotton diffuse.png"\n',
        encoding="utf-8",
    )
    path = tmp_path / "shirt.obj"
    path.write_text(
        "mtllib shirt.mtl\nv 0 0 0\nv 1 0 0\nv 0 1 0\n"
        "usemtl Cotton\nf 1 2 3\n",
        encoding="utf-8",
    )
    assert Path(parse_obj_meshes(path)[0].material_diffuse_texture) == texture.resolve()


def test_obj_parser_reports_empty_and_binary_files(tmp_path: Path):
    empty = tmp_path / "empty.obj"
    empty.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="does not look like"):
        detect_garment_format(empty)
    binary = tmp_path / "model.obj"
    binary.write_bytes(b"\x00\x01\x02")
    with pytest.raises(ValueError, match="does not look like"):
        detect_garment_format(binary)
