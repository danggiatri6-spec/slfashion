from pathlib import Path

from core.skeleton import load_profile, validate_profile, profile_from_dict


FIXTURE = Path(__file__).parent.parent / "examples/fixtures/synthetic_standard.json"


def test_load_synthetic_profile_and_separate_collision_bones():
    profile = load_profile(FIXTURE)
    assert validate_profile(profile) == []
    assert profile.animation_bones == {"mPelvis", "mTorso", "mChest"}
    assert profile.collision_bones == {"PELVIS"}
    assert "PELVIS" not in profile.allowed_bones


def test_detect_parent_cycle():
    profile = profile_from_dict({
        "profile_id": "cycle", "version": "1",
        "bones": [{"name": "a", "parent": "b"}, {"name": "b", "parent": "a"}]
    })
    assert any("cycle" in issue for issue in validate_profile(profile))


def test_detect_bad_bind_matrix():
    profile = profile_from_dict({
        "profile_id": "bad-matrix", "version": "1",
        "bones": [{"name": "a", "bind_matrix": [1, 2, 3]}]
    })
    assert any("bind_matrix" in issue for issue in validate_profile(profile))
