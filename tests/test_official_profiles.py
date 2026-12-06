from pathlib import Path

from core.skeleton import load_profile, validate_profile

ROOT = Path(__file__).parent.parent / "templates" / "skeletons"


def test_official_profiles_keep_hierarchy_and_skin_palette_separate():
    standard = load_profile(ROOT / "sl-standard.json")
    bento = load_profile(ROOT / "sl-bento.json")
    fitted = load_profile(ROOT / "sl-fitted-mesh.json")

    assert validate_profile(standard) == []
    assert validate_profile(bento) == []
    assert validate_profile(fitted) == []

    assert len(standard.bones) == 133
    assert len(standard.allowed_bones) == 26
    assert len([bone for bone in standard.bones if bone.role == "helper"]) == 107
    assert len(bento.allowed_bones) == 133
    assert len(fitted.allowed_bones) == 133
    assert len(fitted.collision_volumes) == 26
    assert not (fitted.allowed_bones & fitted.all_collision_bones)
