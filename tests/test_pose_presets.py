from pathlib import Path

import pytest

from core.rigging.poses import POSE_PRESETS, deform_with_pose, get_pose_preset
from core.rigging.skinning import identity_matrix, transform_point
from core.skeleton import load_profile


ROOT = Path(__file__).resolve().parents[1]


def test_official_sl_bento_profile_evaluates_complete_hierarchy():
    profile = load_profile(ROOT / "templates" / "skeletons" / "sl-bento.json")
    assert len(profile.bones) == 133
    matrices = __import__("core.rigging.pose", fromlist=["build_bind_pose_matrices"]).build_bind_pose_matrices(profile)
    assert len(matrices) == 133
    assert "mShoulderLeft" in matrices
    assert "mKneeRight" in matrices


def test_pose_library_contains_required_garment_stress_poses():
    assert {"neutral", "arms_up", "shoulder_spread", "hip_bend", "knee_bend", "seated"} <= set(POSE_PRESETS)


def test_unknown_pose_name_is_rejected():
    with pytest.raises(ValueError, match="Unknown pose"):
        get_pose_preset("flying")


def test_deform_with_pose_uses_pose_hierarchy_and_lbs():
    profile = load_profile(ROOT / "templates" / "skeletons" / "sl-bento.json")
    # A single point attached to pelvis is invariant under upper-body articulation.
    inverse = {bone.name: identity_matrix() for bone in profile.bones}
    neutral, _ = deform_with_pose(profile, [(0.0, 0.0, 0.0)], [{"mPelvis": 1.0}], inverse, "neutral")
    arms, matrices = deform_with_pose(profile, [(0.0, 0.0, 0.0)], [{"mPelvis": 1.0}], inverse, "arms_up")
    assert neutral == pytest.approx(arms)
    assert "mShoulderLeft" in matrices


def test_pose_rejects_profile_missing_required_bone():
    from core.skeleton.models import Bone, SkeletonProfile
    profile = SkeletonProfile("small", "1", "small", (Bone("mPelvis"),))
    with pytest.raises(ValueError, match="missing bones"):
        deform_with_pose(profile, [], [], {}, "arms_up")
