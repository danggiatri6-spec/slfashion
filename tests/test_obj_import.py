from pathlib import Path

import pytest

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
