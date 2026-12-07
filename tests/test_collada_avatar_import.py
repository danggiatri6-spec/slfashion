import pytest

from core.importers.collada_avatar import parse_collada_avatar
from core.skeleton import Bone, SkeletonProfile


PROFILE = SkeletonProfile(
    "test", "1", "test", (Bone("root"),), max_bones_per_mesh=110,
    max_influences_per_vertex=4, allowed_bones=frozenset({"root"}),
)


def test_avatar_scene_import_links_geometry_and_controller_and_converts_joint_matrices(tmp_path):
    dae = """<COLLADA>
    <asset><unit meter="0.01"/><up_axis>Y_UP</up_axis></asset>
    <library_geometries><geometry id="body"><mesh>
      <source id="pos"><float_array id="pa" count="9">0 0 0 1 0 0 0 1 0</float_array>
        <technique_common><accessor count="3" stride="3"/></technique_common></source>
      <vertices id="verts"><input semantic="POSITION" source="#pos"/></vertices>
      <triangles count="1"><input semantic="VERTEX" source="#verts"/><p>0 1 2</p></triangles>
    </mesh></geometry></library_geometries>
    <library_controllers><controller id="skin"><skin source="#body">
      <source id="joints"><Name_array id="ja" count="1">root</Name_array></source>
      <source id="weights"><float_array id="wa" count="1">1</float_array></source>
      <joints><input semantic="JOINT" source="#joints"/></joints>
      <vertex_weights count="3"><input semantic="JOINT" source="#joints" offset="0"/>
        <input semantic="WEIGHT" source="#weights" offset="1"/>
        <vcount>1 1 1</vcount><v>0 0 0 0 0 0</v></vertex_weights>
    </skin></controller></library_controllers>
    <library_visual_scenes><visual_scene id="Scene">
      <node id="root-node" sid="root" type="JOINT"><translate>0 2 0</translate></node>
      <node id="garment"><instance_controller url="#skin"><skeleton>#root-node</skeleton></instance_controller></node>
    </visual_scene></library_visual_scenes>
    <scene><instance_visual_scene url="#Scene"/></scene>
    </COLLADA>"""
    path = tmp_path / "avatar.dae"
    path.write_text(dae)
    avatar = parse_collada_avatar(path, PROFILE)
    assert len(avatar.meshes) == 1
    assert len(avatar.skins) == 1
    assert avatar.instances[0].kind == "controller"
    assert avatar.instances[0].target_id == "skin"
    assert avatar.instances[0].skeleton_roots == ("root-node",)
    assert avatar.sl_joint_world_matrices["root"][3] == pytest.approx(0.0)
    assert avatar.sl_joint_world_matrices["root"][7] == pytest.approx(0.0)
    assert avatar.sl_joint_world_matrices["root"][11] == pytest.approx(0.02)


def test_avatar_import_rejects_missing_scene_geometry_instance(tmp_path):
    dae = """<COLLADA><library_visual_scenes><visual_scene id="s">
    <node id="n"><instance_geometry url="#missing"/></node>
    </visual_scene></library_visual_scenes><scene><instance_visual_scene url="#s"/></scene></COLLADA>"""
    path = tmp_path / "missing.dae"
    path.write_text(dae)
    with pytest.raises(ValueError, match="missing/unsupported geometry"):
        parse_collada_avatar(path, PROFILE)


def test_avatar_import_rejects_unsupported_node_transform(tmp_path):
    dae = """<COLLADA><library_visual_scenes><visual_scene id="s">
    <node id="n"><lookat>0 0 0 0 0 1 0 1 0</lookat></node>
    </visual_scene></library_visual_scenes><scene><instance_visual_scene url="#s"/></scene></COLLADA>"""
    path = tmp_path / "transform.dae"
    path.write_text(dae)
    with pytest.raises(ValueError, match="Unsupported COLLADA node transform"):
        parse_collada_avatar(path, PROFILE)


def test_avatar_import_rejects_duplicate_ids(tmp_path):
    dae = """<COLLADA><library_visual_scenes><visual_scene id="s">
    <node id="same"/><node id="same"/>
    </visual_scene></library_visual_scenes><scene><instance_visual_scene url="#s"/></scene></COLLADA>"""
    path = tmp_path / "duplicate.dae"
    path.write_text(dae)
    with pytest.raises(ValueError, match="Duplicate COLLADA id"):
        parse_collada_avatar(path, PROFILE)



def test_avatar_import_rejects_instance_node_instead_of_silently_dropping_rig(tmp_path):
    dae = """<COLLADA><library_nodes><node id="shared-rig">
      <node id="root-node" sid="root" type="JOINT"/>
    </node></library_nodes><library_visual_scenes><visual_scene id="s">
      <node id="actor"><instance_node url="#shared-rig"/></node>
    </visual_scene></library_visual_scenes>
    <scene><instance_visual_scene url="#s"/></scene></COLLADA>"""
    path = tmp_path / "instance-node.dae"
    path.write_text(dae)
    with pytest.raises(ValueError, match="instance_node is not supported yet"):
        parse_collada_avatar(path, PROFILE)



def test_avatar_report_lists_controller_instance_and_bind_data(tmp_path):
    from core.importers.collada_avatar import avatar_validation_report

    dae = """<COLLADA><library_geometries><geometry id="body"><mesh>
      <source id="pos"><float_array id="pa" count="9">0 0 0 1 0 0 0 1 0</float_array>
        <technique_common><accessor count="3" stride="3"/></technique_common></source>
      <vertices id="verts"><input semantic="POSITION" source="#pos"/></vertices>
      <triangles count="1"><input semantic="VERTEX" source="#verts"/><p>0 1 2</p></triangles>
    </mesh></geometry></library_geometries>
    <library_controllers><controller id="skin"><skin source="#body">
      <bind_shape_matrix>1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1</bind_shape_matrix>
      <source id="joints"><Name_array id="ja" count="1">root</Name_array></source>
      <source id="weights"><float_array id="wa" count="1">1</float_array></source>
      <joints><input semantic="JOINT" source="#joints"/></joints>
      <vertex_weights count="3"><input semantic="JOINT" source="#joints" offset="0"/>
        <input semantic="WEIGHT" source="#weights" offset="1"/>
        <vcount>1 1 1</vcount><v>0 0 0 0 0 0</v></vertex_weights>
    </skin></controller></library_controllers>
    <library_visual_scenes><visual_scene id="Scene">
      <node id="root-node" sid="root" type="JOINT"/>
      <node id="garment"><instance_controller url="#skin"><skeleton>#root-node</skeleton></instance_controller></node>
    </visual_scene></library_visual_scenes>
    <scene><instance_visual_scene url="#Scene"/></scene></COLLADA>"""
    path = tmp_path / "report.dae"
    path.write_text(dae)
    avatar = parse_collada_avatar(path, PROFILE)
    report = avatar_validation_report(avatar)
    assert report["controller_count"] == 1
    assert report["controllers"][0]["controller_id"] == "skin"
    assert report["controllers"][0]["instance_count"] == 1
    assert report["controllers"][0]["joint_count"] == 1
    assert report["controllers"][0]["inverse_bind_matrix_count"] == 0
    assert report["controllers"][0]["has_bind_shape_matrix"] is True
    assert report["controllers"][0]["geometry_id"] == "body"


def test_avatar_node_matrix_uses_collada_row_major_translation(tmp_path):
    dae = """<COLLADA><library_visual_scenes><visual_scene id="s">
      <node id="pelvis" sid="mPelvis" type="JOINT">
        <matrix>1 0 0 0 0 0 -1 0 0 1 0 1.067015 0 0 0 1</matrix>
      </node>
    </visual_scene></library_visual_scenes>
    <scene><instance_visual_scene url="#s"/></scene></COLLADA>"""
    path = tmp_path / "matrix-order.dae"
    path.write_text(dae, encoding="utf-8")
    avatar = parse_collada_avatar(path, PROFILE)
    world = avatar.nodes[0].world_matrix
    assert world[3] == pytest.approx(0.0)
    assert world[7] == pytest.approx(0.0)
    assert world[11] == pytest.approx(1.067015)
    assert world[12:15] == pytest.approx((0.0, 0.0, 0.0))


def _bind_pose_fixture(tmp_path, joint_names, inverse_matrices, *, child_node=True):
    matrix_source = " ".join(inverse_matrices)
    names = " ".join(joint_names)
    profile_bones = (Bone("root"), Bone("child", "root")) if child_node else (Bone("root"),)
    allowed = frozenset(joint_names)
    dae = f"""<COLLADA>
    <library_geometries><geometry id="body"><mesh>
      <source id="pos"><float_array id="pa" count="9">0 0 0 1 0 0 0 1 0</float_array>
        <technique_common><accessor count="3" stride="3"/></technique_common></source>
      <vertices id="verts"><input semantic="POSITION" source="#pos"/></vertices>
      <triangles count="1"><input semantic="VERTEX" source="#verts"/><p>0 1 2</p></triangles>
    </mesh></geometry></library_geometries>
    <library_controllers><controller id="skin"><skin source="#body">
      <source id="j"><Name_array id="ja" count="{len(joint_names)}">{names}</Name_array></source>
      <source id="ib"><float_array id="iba" count="{16 * len(matrix_source.split()) // 16}">{matrix_source}</float_array>
        <technique_common><accessor source="#iba" count="{len(joint_names)}" stride="16"/></technique_common></source>
      <source id="w"><float_array id="wa" count="1">1</float_array></source>
      <joints><input semantic="JOINT" source="#j"/><input semantic="INV_BIND_MATRIX" source="#ib"/></joints>
      <vertex_weights count="3"><input semantic="JOINT" source="#j" offset="0"/>
        <input semantic="WEIGHT" source="#w" offset="1"/>
        <vcount>1 1 1</vcount><v>0 0 0 0 0 0</v></vertex_weights>
    </skin></controller></library_controllers>
    <library_visual_scenes><visual_scene id="Scene">
      <node id="root-node" sid="root" type="JOINT"><translate>0 0 2</translate>
        {('<node id="child-node" sid="child" type="JOINT"><translate>0 1 0</translate></node>' if child_node else '')}
      </node>
      <node id="garment"><instance_controller url="#skin"><skeleton>#root-node</skeleton></instance_controller></node>
    </visual_scene></library_visual_scenes>
    <scene><instance_visual_scene url="#Scene"/></scene></COLLADA>"""
    path = tmp_path / "bind-fixture.dae"
    path.write_text(dae, encoding="utf-8")
    profile = SkeletonProfile(
        "test", "1", "test", profile_bones, max_bones_per_mesh=len(joint_names),
        max_influences_per_vertex=4, allowed_bones=allowed)
    return parse_collada_avatar(path, profile)


def test_bind_pose_report_checks_world_and_skeleton_object_spaces(tmp_path):
    from core.importers.collada_avatar import avatar_bind_pose_report
    inverse_root = "1 0 0 0 0 1 0 0 0 0 1 -2 0 0 0 1"
    inverse_child = "1 0 0 0 0 1 0 -1 0 0 1 -2 0 0 0 1"
    avatar = _bind_pose_fixture(tmp_path, ("root", "child"),
                                (inverse_root, inverse_child))
    report = avatar_bind_pose_report(avatar)
    assert report["pass_count"] == 1
    assert report["fail_count"] == 0
    item = report["controllers"][0]
    assert item["status"] == "consistent_in_both_spaces"
    assert item["world_space"]["max_vertex_residual"] == pytest.approx(0)
    assert item["skeleton_object_space"]["max_vertex_residual"] == pytest.approx(0)


def test_bind_pose_report_detects_inconsistent_joint_inverse_bind(tmp_path):
    from core.importers.collada_avatar import avatar_bind_pose_report
    inverse_root = "1 0 0 0 0 1 0 0 0 0 1 -2 0 0 0 1"
    wrong_child = "1 0 0 0 0 1 0 -9 0 0 1 -2 0 0 0 1"
    avatar = _bind_pose_fixture(tmp_path, ("root", "child"),
                                (inverse_root, wrong_child))
    report = avatar_bind_pose_report(avatar)
    assert report["fail_count"] == 1
    assert report["controllers"][0]["status"] == "bind_pose_inconsistent"


def test_bind_pose_report_marks_single_joint_palette_inconclusive(tmp_path):
    from core.importers.collada_avatar import avatar_bind_pose_report
    inverse_root = "1 0 0 0 0 1 0 0 0 0 1 -2 0 0 0 1"
    avatar = _bind_pose_fixture(tmp_path, ("root",), (inverse_root,),
                                child_node=False)
    report = avatar_bind_pose_report(avatar)
    assert report["pass_count"] == 0
    assert report["inconclusive_count"] == 1
    assert report["controllers"][0]["status"] == "insufficient_joint_palette_for_consistency_check"
