from core.skeleton import profile_from_dict, validate_profile

def test_allowed_bones_cannot_include_helpers():
    p=profile_from_dict({"profile_id":"p","version":"1","bones":[{"name":"root"},{"name":"helper","role":"helper"}],"allowed_bones":["root","helper"]})
    assert any("non-animation" in e for e in validate_profile(p))

def test_non_finite_bone_values_are_rejected():
    p=profile_from_dict({"profile_id":"p","version":"1","bones":[{"name":"root","position":[0,float("nan"),0]}]})
    assert any("finite" in e for e in validate_profile(p))
