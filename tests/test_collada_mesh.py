from core.export.collada_mesh import parse_collada_meshes

def test_mesh_import_preserves_uv_seams_and_interleaved_indices(tmp_path):
    dae = """<COLLADA><asset><unit meter="0.01"/><up_axis>Z_UP</up_axis></asset>
    <library_geometries><geometry id="seamed"><mesh>
      <source id="pos"><float_array id="pa" count="12">0 0 0 1 0 0 1 1 0 0 1 0</float_array><technique_common><accessor source="#pa" count="4" stride="3"/></technique_common></source>
      <source id="uv"><float_array id="ua" count="10">0 0 1 0 1 1 0 1 0.2 0.2</float_array><technique_common><accessor source="#ua" count="5" stride="2"/></technique_common></source>
      <vertices id="v"><input semantic="POSITION" source="#pos"/></vertices>
      <triangles count="2"><input semantic="VERTEX" source="#v" offset="0"/><input semantic="TEXCOORD" source="#uv" offset="1" set="0"/><p>0 0 1 1 2 2 0 4 2 2 3 3</p></triangles>
    </mesh></geometry></library_geometries></COLLADA>"""
    path=tmp_path/"seam.dae"; path.write_text(dae,encoding="utf-8")
    mesh=parse_collada_meshes(path)[0]
    assert mesh.unit_meter == 0.01 and mesh.up_axis == "Z_UP"
    assert len(mesh.positions) == 4
    assert len(mesh.render_positions) == 5
    assert mesh.render_position_indices.count(0) == 2
    assert len(mesh.render_triangles) == 2

def test_polylist_quad_is_triangulated(tmp_path):
    dae = """<COLLADA><library_geometries><geometry id="quad"><mesh>
      <source id="p"><float_array id="a" count="12">0 0 0 1 0 0 1 1 0 0 1 0</float_array><technique_common><accessor source="#a" count="4" stride="3"/></technique_common></source>
      <vertices id="v"><input semantic="POSITION" source="#p"/></vertices>
      <polylist count="1"><input semantic="VERTEX" source="#v" offset="0"/><vcount>4</vcount><p>0 1 2 3</p></polylist>
    </mesh></geometry></library_geometries></COLLADA>"""
    path=tmp_path/"quad.dae"; path.write_text(dae,encoding="utf-8")
    mesh=parse_collada_meshes(path)[0]
    assert len(mesh.triangles) == 2
