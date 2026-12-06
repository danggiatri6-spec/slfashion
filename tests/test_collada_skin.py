from pathlib import Path

import pytest

from core.export.collada_skin import parse_collada_skins
from core.skeleton import Bone, SkeletonProfile


def _profile():
    return SkeletonProfile("test", "1", "test", (Bone("root"), Bone("child", "root")),
        max_bones_per_mesh=2, max_influences_per_vertex=4,
        allowed_bones=frozenset({"root", "child"}))


def test_collada_vertex_weights_respect_input_offsets(tmp_path: Path):
    dae = """<?xml version="1.0"?>
    <COLLADA xmlns="http://www.collada.org/2005/11/COLLADASchema">
      <library_controllers><controller id="shirt"><skin source="#mesh">
        <source id="joints"><Name_array id="joints-array" count="2">root child</Name_array>
          <technique_common><accessor source="#joints-array" count="2" stride="1"/></technique_common></source>
        <source id="weights"><float_array id="weights-array" count="2">0.25 0.75</float_array>
          <technique_common><accessor source="#weights-array" count="2" stride="1"/></technique_common></source>
        <joints><input semantic="JOINT" source="#joints"/></joints>
        <vertex_weights count="1">
          <input semantic="WEIGHT" source="#weights" offset="2"/>
          <input semantic="JOINT" source="#joints" offset="0"/>
          <input semantic="EXTRA" source="#weights" offset="1"/>
          <vcount>2</vcount><v>0 0 0 1 0 1</v>
        </vertex_weights>
      </skin></controller></library_controllers>
    </COLLADA>"""
    path = tmp_path / "offsets.dae"
    path.write_text(dae, encoding="utf-8")
    result = parse_collada_skins(path, _profile())
    assert len(result) == 1
    assert result[0].joints == ("root", "child")
    assert result[0].vertices == ({"root": 0.25, "child": 0.75},)
    assert result[0].issues == ()


def test_declared_joint_palette_limit_is_checked(tmp_path: Path):
    profile = _profile()
    profile = SkeletonProfile(profile.profile_id, profile.version, profile.label, profile.bones,
        max_bones_per_mesh=1, allowed_bones=profile.allowed_bones)
    dae = """<COLLADA><controller id="x"><skin>
      <source id="j"><Name_array count="2">root child</Name_array></source>
      <source id="w"><float_array count="1">1</float_array></source>
      <joints><input semantic="JOINT" source="#j"/></joints>
      <vertex_weights count="1"><input semantic="JOINT" source="#j" offset="0"/>
      <input semantic="WEIGHT" source="#w" offset="1"/><vcount>1</vcount><v>0 0</v></vertex_weights>
    </skin></controller></COLLADA>"""
    path = tmp_path / "palette.dae"
    path.write_text(dae, encoding="utf-8")
    issues = parse_collada_skins(path, profile)[0].issues
    assert any(issue.code == "too_many_declared_joints" for issue in issues)


def test_inverse_bind_matrices_are_parsed_with_accessor_stride_and_row_major_order(tmp_path: Path):
    identity = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"
    inverse_translation = "1 0 0 -2 0 1 0 0 0 0 1 0 0 0 0 1"
    matrices = f"""<source id="ibm"><float_array id="ibm-array" count="32">{identity} {inverse_translation}</float_array>
      <technique_common><accessor source="#ibm-array" count="2" offset="0" stride="16"/></technique_common></source>"""
    dae = f"""<COLLADA><controller id="x"><skin>
      <source id="j"><Name_array count="2">root child</Name_array></source>
      {matrices}
      <source id="w"><float_array count="1">1</float_array></source>
      <joints><input semantic="INV_BIND_MATRIX" source="#ibm"/>
        <input semantic="JOINT" source="#j"/></joints>
      <vertex_weights count="1"><input semantic="JOINT" source="#j" offset="0"/>
        <input semantic="WEIGHT" source="#w" offset="1"/><vcount>1</vcount><v>0 0</v></vertex_weights>
    </skin></controller></COLLADA>"""
    path = tmp_path / "inverse-bind.dae"
    path.write_text(dae, encoding="utf-8")
    parsed = parse_collada_skins(path, _profile())[0]
    assert len(parsed.inverse_bind_matrices) == 2
    assert parsed.inverse_bind_matrices[0] == pytest.approx((1,0,0,0, 0,1,0,0, 0,0,1,0, 0,0,0,1))
    assert parsed.inverse_bind_matrices[1][3] == pytest.approx(-2)
    assert parsed.inverse_bind_matrices[1][12] == pytest.approx(0)


def test_inverse_bind_matrix_count_must_match_joint_palette(tmp_path: Path):
    matrix = "1 0 0 0 0 1 0 0 0 0 1 0 0 0 0 1"
    dae = f"""<COLLADA><controller id="x"><skin>
      <source id="j"><Name_array count="2">root child</Name_array></source>
      <source id="ibm"><float_array count="16">{matrix}</float_array>
        <technique_common><accessor count="1" stride="16"/></technique_common></source>
      <source id="w"><float_array count="1">1</float_array></source>
      <joints><input semantic="JOINT" source="#j"/>
        <input semantic="INV_BIND_MATRIX" source="#ibm"/></joints>
      <vertex_weights count="1"><input semantic="JOINT" source="#j" offset="0"/>
        <input semantic="WEIGHT" source="#w" offset="1"/><vcount>1</vcount><v>0 0</v></vertex_weights>
    </skin></controller></COLLADA>"""
    path = tmp_path / "bad-count.dae"
    path.write_text(dae, encoding="utf-8")
    with pytest.raises(ValueError, match="inverse bind matrices"):
        parse_collada_skins(path, _profile())
