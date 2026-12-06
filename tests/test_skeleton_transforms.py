import math

import pytest

from core.skeleton.models import Bone, SkeletonProfile
from core.skeleton.transforms import (
    joint_local_matrix_from_bone, profile_joint_local_matrices,
)


def _profile(*bones):
    return SkeletonProfile("test", "1", "test", tuple(bones))


def test_joint_local_matrix_uses_viewer_degree_rotation_and_translation():
    matrix = joint_local_matrix_from_bone(Bone(
        "joint", position=(1., 2., 3.), rotation=(0., 0., 90.),
        scale=(1., 1., 1.)))
    # Viewer composition is S * Rx * Ry * Rz * T.
    assert matrix == pytest.approx((
        0., -1., 0., -2.,
        1., 0., 0., 1.,
        0., 0., 1., 3.,
        0., 0., 0., 1.,
    ), abs=1e-9)


def test_profile_matrix_builder_includes_ancestors_and_explicit_bind_matrix():
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    profile = _profile(
        Bone("root", bind_matrix=identity),
        Bone("child", parent="root", position=(0., 0., 1.),
             rotation=(0., 0., 0.), scale=(1., 1., 1.)),
        Bone("unused"),
    )
    matrices = profile_joint_local_matrices(profile, {"child"})
    assert set(matrices) == {"root", "child"}
    assert matrices["root"] == identity
    assert matrices["child"][11] == 1.


def test_profile_matrix_builder_rejects_incomplete_transform_data():
    with pytest.raises(ValueError, match="position, rotation, and scale"):
        profile_joint_local_matrices(_profile(Bone("root")), {"root"})


def test_profile_matrix_builder_rejects_unknown_joint():
    with pytest.raises(ValueError, match="unknown profile joints"):
        profile_joint_local_matrices(_profile(Bone("root")), {"missing"})
