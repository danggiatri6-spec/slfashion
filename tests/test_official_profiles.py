from pathlib import Path

from core.skeleton import import_avatar_skeleton_xml, load_profile, validate_profile

ROOT = Path(__file__).parent.parent
PROFILE_DIR = ROOT / "templates" / "skeletons"
SOURCE = ROOT / "vendor" / "secondlife" / "avatar_skeleton.xml"
REVISION = "dafb28b207a4c0f96235a3789f289d5c843025a2"
SOURCE_URL = f"https://github.com/secondlife/viewer/blob/{REVISION}/indra/newview/character/avatar_skeleton.xml"


def test_official_profiles_keep_hierarchy_and_skin_palette_separate():
    standard = load_profile(PROFILE_DIR / "sl-standard.json")
    bento = load_profile(PROFILE_DIR / "sl-bento.json")
    fitted = load_profile(PROFILE_DIR / "sl-fitted-mesh.json")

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


def test_checked_in_profiles_match_pinned_source_import():
    for profile_id, kind in (
        ("sl-standard", "standard"),
        ("sl-bento", "bento"),
        ("sl-fitted-mesh", "fitted_mesh"),
    ):
        actual = load_profile(PROFILE_DIR / f"{profile_id}.json")
        expected = import_avatar_skeleton_xml(
            SOURCE, profile_id=profile_id, version=REVISION[:12],
            profile_kind=kind, source=SOURCE_URL, source_license="LGPL-2.1",
        )
        assert actual.bones == expected.bones
        assert actual.allowed_bones == expected.allowed_bones
        assert actual.collision_volumes == expected.collision_volumes
        assert actual.source == expected.source
        assert actual.source_license == expected.source_license
