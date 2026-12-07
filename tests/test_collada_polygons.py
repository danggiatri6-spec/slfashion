import pytest
from core.export.collada_mesh import parse_collada_meshes


def test_polygons_multiple_p_elements_are_triangulated_and_keep_uv_corner_data(tmp_path):
    dae = """<COLLADA><library_geometries><geometry id="shirt"><mesh>
      <source id="pos"><float_array id="pa" count="21">0 0 0 2 0 0 2 2 0 1 1 0 0 2 0 3 0 0 4 0 0</float_array><technique_common><accessor source="#pa" count="7" stride="3"/></technique_common></source>
      <source id="uv"><float_array id="ua" count="14">0 0 1 0 1 1 .5 .5 0 1 0 0 1 0</float_array><technique_common><accessor source="#ua" count="7" stride="2"/></technique_common></source>
      <vertices id="v"><input semantic="POSITION" source="#pos"/></vertices>
      <polygons count="2"><input semantic="VERTEX" source="#v" offset="0"/><input semantic="TEXCOORD" source="#uv" offset="1" set="0"/>
        <p>0 0 1 1 2 2 3 3 4 4</p><p>0 0 5 5 6 6</p>
      </polygons>
    </mesh></geometry></library_geometries></COLLADA>"""
    path = tmp_path / "polygons.dae"
    path.write_text(dae, encoding="utf-8")
    mesh = parse_collada_meshes(path)[0]
    assert len(mesh.triangles) == 4
    assert len(mesh.render_triangles) == 4
    assert len(mesh.render_texcoords) == 1
    assert all(len(triangle) == 3 for triangle in mesh.render_triangles)


def test_polygons_with_holes_fail_explicitly(tmp_path):
    dae = """<COLLADA><library_geometries><geometry id="g"><mesh>
      <source id="p"><float_array id="a" count="9">0 0 0 1 0 0 0 1 0</float_array><technique_common><accessor source="#a" count="3" stride="3"/></technique_common></source>
      <vertices id="v"><input semantic="POSITION" source="#p"/></vertices>
      <polygons count="1"><input semantic="VERTEX" source="#v"/><ph><p>0 1 2</p><h>0 1 2</h></ph></polygons>
    </mesh></geometry></library_geometries></COLLADA>"""
    path = tmp_path / "holes.dae"
    path.write_text(dae, encoding="utf-8")
    with pytest.raises(ValueError, match="holes"):
        parse_collada_meshes(path)


def test_polygons_declared_count_mismatch_is_rejected(tmp_path):
    dae = """<COLLADA><library_geometries><geometry id="g"><mesh>
      <source id="p"><float_array id="a" count="9">0 0 0 1 0 0 0 1 0</float_array><technique_common><accessor source="#a" count="3" stride="3"/></technique_common></source>
      <vertices id="v"><input semantic="POSITION" source="#p"/></vertices>
      <polygons count="2"><input semantic="VERTEX" source="#v"/><p>0 1 2</p></polygons>
    </mesh></geometry></library_geometries></COLLADA>"""
    path = tmp_path / "bad-count.dae"
    path.write_text(dae, encoding="utf-8")
    with pytest.raises(ValueError, match="polygons count"):
        parse_collada_meshes(path)
