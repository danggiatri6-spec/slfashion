import pytest
from core.export.collada_mesh import parse_collada_meshes
from core.export.collada_skin import parse_collada_skins, validate_skin_geometry_links
from core.skeleton import Bone, SkeletonProfile

def test_nested_vertices_uv_input_is_resolved(tmp_path):
    dae="""<COLLADA><library_geometries><geometry id="g"><mesh>
    <source id="p"><float_array id="pa" count="9">0 0 0 1 0 0 0 1 0</float_array><technique_common><accessor count="3" stride="3"/></technique_common></source>
    <source id="uv"><float_array id="ua" count="6">0 0 1 0 0 1</float_array><technique_common><accessor count="3" stride="2"/></technique_common></source>
    <vertices id="v"><input semantic="POSITION" source="#p"/><input semantic="TEXCOORD" source="#uv" set="0"/></vertices>
    <triangles count="1"><input semantic="VERTEX" source="#v" offset="0"/><p>0 1 2</p></triangles>
    </mesh></geometry></library_geometries></COLLADA>"""
    path=tmp_path/"nested.dae"; path.write_text(dae)
    m=parse_collada_meshes(path)[0]
    assert m.render_texcoords == ((0,((0.,0.),(1.,0.),(0.,1.))),)

def test_float_array_declared_count_mismatch_is_rejected(tmp_path):
    dae="""<COLLADA><library_geometries><geometry id="g"><mesh>
    <source id="p"><float_array id="a" count="99">0 0 0</float_array><technique_common><accessor count="1" stride="3"/></technique_common></source>
    <vertices id="v"><input semantic="POSITION" source="#p"/></vertices>
    </mesh></geometry></library_geometries></COLLADA>"""
    p=tmp_path/"bad.dae"; p.write_text(dae)
    with pytest.raises(ValueError,match="count"):
        parse_collada_meshes(p)

def test_controller_skin_source_geometry_and_vertex_count_validation(tmp_path):
    profile=SkeletonProfile("t","1","t",(Bone("root"),),max_bones_per_mesh=1,max_influences_per_vertex=4,allowed_bones=frozenset({"root"}))
    dae="""<COLLADA><library_controllers><controller id="skin"><skin source="#body">
    <source id="j"><Name_array count="1">root</Name_array></source>
    <source id="w"><float_array count="1">1</float_array></source>
    <joints><input semantic="JOINT" source="#j"/></joints>
    <vertex_weights count="1"><input semantic="JOINT" source="#j" offset="0"/><input semantic="WEIGHT" source="#w" offset="1"/><vcount>1</vcount><v>0 0</v></vertex_weights>
    </skin></controller></library_controllers></COLLADA>"""
    p=tmp_path/"skin.dae"; p.write_text(dae)
    skin=parse_collada_skins(p,profile)[0]
    assert skin.source_geometry_id=="body"
    class Mesh:
        geometry_id="body"
        positions=((0.,0.,0.),(1.,0.,0.))
    with pytest.raises(ValueError,match="weighted vertex count"):
        validate_skin_geometry_links([Mesh()],[skin])
