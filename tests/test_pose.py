import math

import pytest

from core.rigging.pose import build_bind_pose_matrices, build_joint_global_matrices
from core.rigging.skinning import SkinningError, transform_point
from core.skeleton.models import Bone, SkeletonProfile


def profile():
    return SkeletonProfile("pose-test", "1", "pose test", (
        Bone("root", position=(1, 0, 0)),
        Bone("arm", parent="root", position=(0, 2, 0)),
        Bone("hand", parent="arm", position=(0, 3, 0)),
    ))


def test_hierarchy_composes_parent_and_child_translations():
    matrices = build_bind_pose_matrices(profile())
    assert transform_point(matrices["hand"], (0, 0, 0)) == pytest.approx((1, 5, 0))


def test_parent_rotation_moves_child_world_position():
    matrices = build_joint_global_matrices(profile(), rotation_overrides={"root": (0, 0, 90)})
    assert transform_point(matrices["arm"], (0, 0, 0)) == pytest.approx((-1, 0, 0), abs=1e-8)
    assert transform_point(matrices["hand"], (0, 0, 0)) == pytest.approx((-4, 0, 0), abs=1e-8)


def test_child_rotation_does_not_move_its_joint_origin():
    matrices = build_joint_global_matrices(profile(), rotation_overrides={"arm": (0, 0, 45)})
    assert transform_point(matrices["arm"], (0, 0, 0)) == pytest.approx((1, 2, 0))


def test_rotation_override_replaces_neutral_local_rotation():
    bones = (Bone("root", rotation=(0, 0, 90)),)
    p = SkeletonProfile("pose-test", "1", "pose test", bones)
    neutral = build_bind_pose_matrices(p)
    override = build_joint_global_matrices(p, rotation_overrides={"root": (0, 0, 0)})
    assert transform_point(neutral["root"], (1, 0, 0)) == pytest.approx((0, 1, 0))
    assert transform_point(override["root"], (1, 0, 0)) == pytest.approx((1, 0, 0))


def test_unknown_pose_bone_is_rejected():
    with pytest.raises(SkinningError, match="unknown bones"):
        build_joint_global_matrices(profile(), rotation_overrides={"not-a-bone": (0, 0, 0)})


def test_profile_cycle_is_rejected():
    cyclic = SkeletonProfile("cycle", "1", "cycle", (
        Bone("a", parent="b"), Bone("b", parent="a")))
    with pytest.raises(SkinningError, match="parent cycle"):
        build_bind_pose_matrices(cyclic)
