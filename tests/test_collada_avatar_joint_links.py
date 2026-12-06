import pytest

from core.importers.collada_avatar import parse_collada_avatar
from core.skeleton import Bone, SkeletonProfile


PROFILE = SkeletonProfile(
    "test", "1", "test", (Bone("root"),), max_bones_per_mesh=110,
    max_influences_per_vertex=4, allowed_bones=frozenset({"root"}),
)


def _scene_dae(skeleton_ref="#root-node", joint_sid="root"):
    return f"""<COLLADA>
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
      <node id="root-node" sid="{joint_sid}" type="JOINT"/>
      <node id="garment"><instance_controller url="#skin"><skeleton>{skeleton_ref}</skeleton></instance_controller></node>
    </visual_scene></library_visual_scenes>
    <scene><instance_visual_scene url="#Scene"/></scene>
    </COLLADA>"""


def test_controller_joint_names_resolve_beneath_skeleton_root(tmp_path):
    path = tmp_path / "valid.dae"
    path.write_text(_scene_dae())
    avatar = parse_collada_avatar(path, PROFILE)
    assert avatar.instances[0].skeleton_roots == ("root-node",)


def test_controller_rejects_joint_not_found_in_scene(tmp_path):
    path = tmp_path / "missing-joint.dae"
    path.write_text(_scene_dae(joint_sid="not-root"))
    with pytest.raises(ValueError, match="joint 'root' cannot be resolved"):
        parse_collada_avatar(path, PROFILE)


def test_controller_rejects_skeleton_root_outside_active_scene(tmp_path):
    path = tmp_path / "missing-root.dae"
    dae = _scene_dae(skeleton_ref="#other-root")
    dae = dae.replace(
        "</library_visual_scenes>",
        '<visual_scene id="other"><node id="other-root" sid="root" type="JOINT"/></visual_scene></library_visual_scenes>',
    )
    path.write_text(dae)
    with pytest.raises(ValueError, match="not in the active visual_scene"):
        parse_collada_avatar(path, PROFILE)
