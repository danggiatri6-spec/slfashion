from pathlib import Path

from core.skeleton import import_avatar_skeleton_xml, validate_profile


XML = Path(__file__).parent / "fixtures/tiny_avatar_skeleton.xml"


def test_xml_import_keeps_collision_volumes_out_of_joint_tree():
    profile = import_avatar_skeleton_xml(XML, profile_id="test.sl", version="1", profile_kind="fitted_mesh")
    assert validate_profile(profile) == []
    assert profile.parent_map == {"mPelvis": None, "mTorso": "mPelvis"}
    assert profile.all_collision_bones == {"PELVIS"}
    assert profile.collision_volumes[0].parent_bone == "mPelvis"
    assert "PELVIS" not in profile.allowed_bones
    assert profile.allowed_bones == profile.bone_names


def test_standard_profile_excludes_bento_and_collision_joints():
    profile = import_avatar_skeleton_xml(
        XML, profile_id="test.standard", version="1", profile_kind="standard"
    )
    assert profile.bone_names == {"mPelvis", "mTorso"}
    assert profile.collision_volumes == ()
    assert profile.allowed_bones == profile.bone_names
