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


def test_profile_world_matrices_compose_parent_before_child():
    from core.skeleton.transforms import profile_joint_world_matrices
    profile = _profile(
        Bone("root", position=(1., 0., 0.), rotation=(0., 0., 0.),
             scale=(1., 1., 1.)),
        Bone("child", parent="root", position=(0., 2., 0.),
             rotation=(0., 0., 0.), scale=(1., 1., 1.)),
    )
    world = profile_joint_world_matrices(profile, {"child"})
    assert world["child"][3] == pytest.approx(1.)
    assert world["child"][7] == pytest.approx(2.)


def test_inverse_bind_matrices_are_inverse_world_bind_in_joint_order():
    from core.skeleton.transforms import profile_inverse_bind_matrices
    profile = _profile(
        Bone("root", position=(1., 0., 0.), rotation=(0., 0., 0.),
             scale=(1., 1., 1.)),
        Bone("child", parent="root", position=(0., 2., 0.),
             rotation=(0., 0., 0.), scale=(1., 1., 1.)),
    )
    inverse_root, inverse_child = profile_inverse_bind_matrices(
        profile, ("root", "child"))
    assert inverse_root[3] == pytest.approx(-1.)
    assert inverse_child[3] == pytest.approx(-1.)
    assert inverse_child[7] == pytest.approx(-2.)


def test_inverse_bind_rejects_singular_joint_transform():
    from core.skeleton.transforms import profile_inverse_bind_matrices
    profile = _profile(Bone(
        "root", position=(0., 0., 0.), rotation=(0., 0., 0.),
        scale=(1., 0., 1.)))
    with pytest.raises(ValueError, match="singular"):
        profile_inverse_bind_matrices(profile, ("root",))
