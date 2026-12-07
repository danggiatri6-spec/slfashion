import pytest
from core.export.collada_mesh import ColladaMesh, parse_collada_meshes
from core.export.collada_writer import serialize_collada_geometry

from dataclasses import replace

def _material_mesh():
    return ColladaMesh("cloth", ((0.,0.,0.),(1.,0.,0.),(0.,1.,0.)), ((0,1,2),),
        ((0.,0.,0.),(1.,0.,0.),(0.,1.,0.)), ((0,1,2),), (0,1,2),
        (None,None,None), (), (), 1.0, "Z_UP", material_name="Cotton")



def test_geometry_writer_roundtrips_uv_seams_and_render_vertices(tmp_path):
    mesh = ColladaMesh(
        geometry_id="shirt",
        positions=((0., 0., 0.), (1., 0., 0.), (0., 1., 0.)),
        triangles=((0, 1, 2),),
        render_positions=((0., 0., 0.), (1., 0., 0.), (0., 1., 0.), (0., 0., 0.)),
        render_triangles=((0, 1, 2), (3, 2, 1)),
        render_position_indices=(0, 1, 2, 0),
        render_normals=((0., 0., 1.),) * 4,
        texcoords=((0, "uv", ((0., 0.), (1., 0.), (0., 1.))),),
        render_texcoords=((0, ((0., 0.), (1., 0.), (0., 1.), (0.25, 0.25))),),
        unit_meter=1.0, up_axis="Z_UP",
    )
    target = tmp_path / "roundtrip.dae"
    target.write_text(serialize_collada_geometry([mesh]), encoding="utf-8")
    parsed = parse_collada_meshes(target)
    assert len(parsed) == 1
    result = parsed[0]
    assert result.positions == mesh.positions
    assert result.render_position_indices == mesh.render_position_indices
    assert result.render_triangles == mesh.render_triangles
    assert result.render_texcoords == mesh.render_texcoords
    assert result.render_normals == mesh.render_normals


def test_geometry_writer_rejects_incomplete_uvs():
    mesh = ColladaMesh(
        "bad", ((0.,0.,0.),(1.,0.,0.),(0.,1.,0.)), ((0,1,2),),
        ((0.,0.,0.),(1.,0.,0.),(0.,1.,0.)), ((0,1,2),), (0,1,2),
        (None,None,None), (), ((0, ((0.,0.), None, (0.,1.))),), 1.0, "Z_UP")
    import pytest
    with pytest.raises(ValueError, match="incomplete"):
        serialize_collada_geometry([mesh])


def test_geometry_writer_emits_diffuse_texture_material():
    import xml.etree.ElementTree as ET
    xml = serialize_collada_geometry(
        [_material_mesh()], material_texture_uris={"Cotton": "garment_materials/textures/albedo.png"})
    root = ET.fromstring(xml)
    ns = {"c": "http://www.collada.org/2005/11/COLLADASchema"}
    triangles = root.find(".//c:triangles", ns)
    assert triangles.get("material") == "Cotton"
    assert root.find(".//c:image/c:init_from", ns).text == "garment_materials/textures/albedo.png"
    assert root.find(".//c:diffuse/c:texture", ns).get("texcoord") == "CHANNEL0"
    assert root.find(".//c:material/c:instance_effect", ns) is not None


@pytest.mark.parametrize("uri", [
    "../outside.png",
    "%2e%2e/outside.png",
    "folder/%2E%2E/outside.png",
    "/absolute/texture.png",
    "C:/textures/texture.png",
    "file:///tmp/texture.png",
    "//server/share/texture.png",
    "textures/texture.png?download=1",
    "textures/texture.png#fragment",
])
def test_material_texture_uri_rejects_nonportable_or_traversal_paths(uri):
    import pytest
    import xml.etree.ElementTree as ET
    with pytest.raises(ValueError, match="unsafe material texture URI"):
        serialize_collada_geometry(
            [_material_mesh()], material_texture_uris={"Cotton": uri})


def test_material_texture_uri_allows_encoded_spaces_and_subdirectories():
    import xml.etree.ElementTree as ET
    xml = serialize_collada_geometry(
        [_material_mesh()],
        material_texture_uris={"Cotton": "materials/fabric%20albedo.png"})
    root = ET.fromstring(xml)
    ns = {"c": "http://www.collada.org/2005/11/COLLADASchema"}
    assert root.find(".//c:image/c:init_from", ns).text == "materials/fabric%20albedo.png"


@pytest.mark.parametrize("color", [
    (float("nan"), 0.5, 0.5, 1.0),
    (0.5, float("inf"), 0.5, 1.0),
    (-0.1, 0.5, 0.5, 1.0),
    (0.5, 0.5, 1.1, 1.0),
    (1.0, 1.0, 1.0),
])
def test_material_diffuse_color_rejects_invalid_values(color):
    import pytest
    from dataclasses import replace
    with pytest.raises(ValueError, match="diffuse color"):
        serialize_collada_geometry([replace(_material_mesh(), material_diffuse_color=color)])
