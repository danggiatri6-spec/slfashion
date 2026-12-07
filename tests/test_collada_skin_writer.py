from core.export.collada_mesh import ColladaMesh
from core.export.collada_skin import ColladaSkin, parse_collada_skins
from core.export.collada_writer import serialize_collada_skinned_geometry
from core.skeleton.models import Bone, SkeletonProfile


def _mesh():
    return ColladaMesh(
        "body", ((0., 0., 0.), (1., 0., 0.), (0., 1., 0.)), ((0, 1, 2),),
        ((0., 0., 0.), (1., 0., 0.), (0., 1., 0.)), ((0, 1, 2),),
        (0, 1, 2), (None, None, None), (), (), 1.0, "Z_UP")


def test_skin_controller_roundtrips_joints_weights_and_matrices(tmp_path):
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    translated = (1., 0., 0., 2., 0., 1., 0., 3.,
                  0., 0., 1., 4., 0., 0., 0., 1.)
    skin = ColladaSkin(
        "body-skin", "body", ("mPelvis", "mTorso"),
        ({"mPelvis": 1.0}, {"mPelvis": 0.25, "mTorso": 0.75}, {"mTorso": 1.0}),
        identity, inverse_bind_matrices=(identity, translated))
    path = tmp_path / "skinned.dae"
    path.write_text(serialize_collada_skinned_geometry([_mesh()], [skin]), encoding="utf-8")
    profile = SkeletonProfile(
        profile_id="test", version="1", label="test",
        bones=(Bone("mPelvis"), Bone("mTorso")),
        max_bones_per_mesh=None,
    )
    parsed = parse_collada_skins(path, profile=profile)
    result = parsed[0]
    assert result.joints == skin.joints
    assert result.vertices == skin.vertices
    assert result.bind_shape_matrix == skin.bind_shape_matrix
    assert result.inverse_bind_matrices == skin.inverse_bind_matrices


def test_skin_writer_rejects_missing_inverse_bind_matrices():
    import pytest
    skin = ColladaSkin("missing-bind", "body", ("mPelvis",),
                       ({"mPelvis": 1.0}, {}, {}), None)
    with pytest.raises(ValueError, match="inverse bind matrices are required"):
        serialize_collada_skinned_geometry([_mesh()], [skin])


def test_skin_writer_rejects_unknown_joint():
    import pytest
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    skin = ColladaSkin("bad-skin", "body", ("mPelvis",),
                       ({"mMissing": 1.0}, {}, {}), None,
                       inverse_bind_matrices=(identity,))
    with pytest.raises(ValueError, match="undeclared joint"):
        serialize_collada_skinned_geometry([_mesh()], [skin])


def test_joint_palette_split_keeps_triangles_and_remaps_weights():
    from core.export.collada_writer import split_skinned_mesh_by_joint_palette
    from dataclasses import replace
    mesh = _mesh()
    mesh = replace(mesh, triangles=((0, 1, 2), (0, 1, 2)),
                   render_triangles=((0, 1, 2), (0, 1, 2)))
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    skin = ColladaSkin("s", "body", ("A", "B"),
                       ({"A": 1.}, {"A": 1.}, {"B": 1.}), identity,
                       inverse_bind_matrices=(identity, identity))
    chunks = split_skinned_mesh_by_joint_palette(mesh, skin, 2)
    assert len(chunks) == 1
    cm, cs = chunks[0]
    assert cm.triangles == ((0, 1, 2), (0, 1, 2))
    assert cs.joints == ("A", "B")
    assert cs.vertices == skin.vertices


def test_joint_palette_split_rejects_triangle_over_limit():
    import pytest
    from core.export.collada_writer import split_skinned_mesh_by_joint_palette
    mesh = _mesh()
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    skin = ColladaSkin("s", "body", ("A", "B", "C"),
                       ({"A": 1.}, {"B": 1.}, {"C": 1.}), identity)
    with pytest.raises(ValueError, match="triangle requires 3 joints"):
        split_skinned_mesh_by_joint_palette(mesh, skin, 2)


def test_skinned_scene_exports_joint_hierarchy_and_controller_instances(tmp_path):
    from core.export.collada_writer import serialize_collada_skinned_scene
    from core.importers.collada_avatar import parse_collada_avatar
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    profile = SkeletonProfile(
        profile_id="test", version="1", label="test",
        bones=(Bone("mPelvis", position=(0., 0., 0.), rotation=(0., 0., 0.), scale=(1., 1., 1.)), Bone("mTorso", parent="mPelvis")),
        max_bones_per_mesh=110)
    skin = ColladaSkin("body-skin", "body", ("mPelvis", "mTorso"),
                       ({"mPelvis": 1.}, {"mPelvis": 1.}, {"mTorso": 1.}),
                       identity, inverse_bind_matrices=(identity, identity))
    xml = serialize_collada_skinned_scene(
        [_mesh()], [skin], profile,
        {"mPelvis": identity, "mTorso": identity})
    path = tmp_path / "scene.dae"
    path.write_text(xml, encoding="utf-8")
    avatar = parse_collada_avatar(path, profile)
    assert avatar.visual_scene_id == "SLScene"
    assert {node.sid for node in avatar.nodes if node.node_type == "JOINT"} == {
        "mPelvis", "mTorso"}
    assert len([item for item in avatar.instances if item.kind == "controller"]) == 1



def test_skinned_scene_derives_joint_matrices_from_viewer_profile(tmp_path):
    from core.export.collada_writer import serialize_collada_skinned_scene
    from core.importers.collada_avatar import parse_collada_avatar
    profile = SkeletonProfile(
        profile_id="test", version="1", label="test",
        bones=(
            Bone("mPelvis", position=(0., 0., 1.), rotation=(0., 0., 0.),
                 scale=(1., 1., 1.)),
            Bone("mTorso", parent="mPelvis", position=(0., 0., 0.5),
                 rotation=(0., 0., 0.), scale=(1., 1., 1.)),
        ),
        max_bones_per_mesh=110)
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    skin = ColladaSkin("body-skin", "body", ("mPelvis", "mTorso"),
                       ({"mPelvis": 1.}, {"mPelvis": 1.}, {"mTorso": 1.}),
                       identity, inverse_bind_matrices=(identity, identity))
    xml = serialize_collada_skinned_scene([_mesh()], [skin], profile)
    path = tmp_path / "derived-scene.dae"
    path.write_text(xml, encoding="utf-8")
    avatar = parse_collada_avatar(path, profile)
    joints = {node.sid: node for node in avatar.nodes if node.node_type == "JOINT"}
    assert set(joints) == {"mPelvis", "mTorso"}
    assert joints["mPelvis"].local_matrix[11] == 1.
    assert joints["mTorso"].local_matrix[11] == 0.5


def test_skinned_scene_rejects_non_z_up_profile_derived_matrices():
    import pytest
    from core.export.collada_writer import serialize_collada_skinned_scene
    profile = SkeletonProfile(
        profile_id="test", version="1", label="test",
        bones=(Bone("mPelvis", position=(0., 0., 0.), rotation=(0., 0., 0.),
                    scale=(1., 1., 1.)),),
        max_bones_per_mesh=None)
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    skin = ColladaSkin("body-skin", "body", ("mPelvis",),
                       ({"mPelvis": 1.}, {"mPelvis": 1.}, {"mPelvis": 1.}),
                       identity, inverse_bind_matrices=(identity,))
    with pytest.raises(ValueError, match="up_axis='Z_UP'"):
        serialize_collada_skinned_scene(
            [_mesh()], [skin], profile, up_axis="Y_UP")


def test_scene_writer_generates_inverse_bind_matrices_from_profile(tmp_path):
    from core.export.collada_writer import serialize_collada_skinned_scene
    from core.export.collada_skin import parse_collada_skins
    profile = SkeletonProfile(
        profile_id="test", version="1", label="test",
        bones=(
            Bone("mPelvis", position=(0., 0., 1.), rotation=(0., 0., 0.),
                 scale=(1., 1., 1.)),
            Bone("mTorso", parent="mPelvis", position=(0., 0., 0.5),
                 rotation=(0., 0., 0.), scale=(1., 1., 1.)),
        ), max_bones_per_mesh=110)
    skin = ColladaSkin(
        "body-skin", "body", ("mPelvis", "mTorso"),
        ({"mPelvis": 1.}, {"mPelvis": 1.}, {"mTorso": 1.}),
        None)
    path = tmp_path / "auto-inverse-bind.dae"
    path.write_text(serialize_collada_skinned_scene([_mesh()], [skin], profile),
                   encoding="utf-8")
    parsed = parse_collada_skins(path, profile)[0]
    assert parsed.inverse_bind_matrices[0][11] == -1.
    assert parsed.inverse_bind_matrices[1][11] == -1.5


def test_skinned_scene_binds_material_texture_to_controller_instance():
    import xml.etree.ElementTree as ET
    from dataclasses import replace
    from core.export.collada_writer import serialize_collada_skinned_scene

    mesh = replace(
        _mesh(),
        material_name="Cotton",
        material_diffuse_color=(0.8, 0.7, 0.6, 1.0),
        render_texcoords=((0, ((0., 0.), (1., 0.), (0., 1.))),),
        texcoords=((0, "uv", ((0., 0.), (1., 0.), (0., 1.))),),
    )
    profile = SkeletonProfile(
        profile_id="test", version="1", label="test",
        bones=(Bone("mPelvis", position=(0., 0., 0.), rotation=(0., 0., 0.), scale=(1., 1., 1.)),), max_bones_per_mesh=110,
    )
    skin = ColladaSkin(
        "cloth-skin", "body", ("mPelvis",),
        ({"mPelvis": 1.0}, {"mPelvis": 1.0}, {"mPelvis": 1.0}),
        None,
    )
    xml = serialize_collada_skinned_scene(
        [mesh], [skin], profile,
        material_texture_uris={"Cotton": "materials/fabric%20albedo.png"},
    )
    root = ET.fromstring(xml)
    ns = {"c": "http://www.collada.org/2005/11/COLLADASchema"}

    material = root.find(".//c:library_materials/c:material[@name='Cotton']", ns)
    assert material is not None
    material_id = material.get("id")
    image_uri = root.find(".//c:library_images/c:image/c:init_from", ns)
    assert image_uri is not None
    assert image_uri.text == "materials/fabric%20albedo.png"

    instance = root.find(".//c:instance_controller", ns)
    assert instance is not None
    binding = instance.find("c:bind_material/c:technique_common/c:instance_material", ns)
    assert binding is not None
    assert binding.get("symbol") == "Cotton"
    assert binding.get("target") == "#" + material_id
    vertex_input = binding.find("c:bind_vertex_input", ns)
    assert vertex_input is not None
    assert vertex_input.attrib == {
        "semantic": "CHANNEL0", "input_semantic": "TEXCOORD", "input_set": "0"
    }
    triangles = root.find(".//c:geometry/c:mesh/c:triangles", ns)
    assert triangles is not None and triangles.get("material") == "Cotton"
