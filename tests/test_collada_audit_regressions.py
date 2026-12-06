import pytest
from core.export.collada_skin import parse_collada_skins
from core.skeleton import Bone, SkeletonProfile

def _profile():
    return SkeletonProfile("test", "1", "test", (Bone("root"),), max_bones_per_mesh=1, max_influences_per_vertex=4, allowed_bones=frozenset({"root"}))

def test_accessor_stride_zero_is_rejected_before_default_count_division(tmp_path):
    p=tmp_path/"zero-stride.dae"
    p.write_text('''<COLLADA><controller id="x"><skin><source id="j"><Name_array count="1">root</Name_array><technique_common><accessor count="1" stride="0"/></technique_common></source><joints><input semantic="JOINT" source="#j"/></joints><vertex_weights count="1"><input semantic="JOINT" source="#j" offset="0"/><input semantic="WEIGHT" source="#w" offset="1"/><vcount>1</vcount><v>0 0</v></vertex_weights><source id="w"><float_array count="1">1</float_array></source></skin></controller></COLLADA>''',encoding="utf-8")
    with pytest.raises(ValueError,match="stride/offset"):
        parse_collada_skins(p,_profile())

def test_rejects_dtd_in_collada(tmp_path):
    p=tmp_path/"dtd.dae"; p.write_text('<!DOCTYPE x><COLLADA/>',encoding="utf-8")
    with pytest.raises(ValueError,match="DTD"):
        parse_collada_skins(p,_profile())
