import pytest

from core.rigging.skinning import SkinningError, identity_matrix, skin_vertices


def translation(x, y, z):
    return (1,0,0,x, 0,1,0,y, 0,0,1,z, 0,0,0,1)


def test_identity_pose_preserves_vertex():
    assert skin_vertices([(1, 2, 3)], [{"root": 1.0}],
        {"root": identity_matrix()}, {"root": identity_matrix()}) == ((1.0, 2.0, 3.0),)


def test_joint_translation_moves_vertex():
    assert skin_vertices([(1, 2, 3)], [{"root": 1.0}],
        {"root": translation(4, -1, 2)}, {"root": identity_matrix()}) == ((5.0, 1.0, 5.0),)


def test_inverse_bind_cancels_bind_pose_translation():
    assert skin_vertices([(1, 0, 0)], [{"root": 1.0}],
        {"root": translation(3, 0, 0)}, {"root": translation(-3, 0, 0)}) == ((1.0, 0.0, 0.0),)


def test_two_joint_blend_is_linear():
    assert skin_vertices([(0, 0, 0)], [{"a": 0.25, "b": 0.75}],
        {"a": translation(4, 0, 0), "b": translation(0, 4, 0)},
        {"a": identity_matrix(), "b": identity_matrix()}) == ((1.0, 3.0, 0.0),)


def test_non_normalized_weights_are_rejected_by_default():
    with pytest.raises(SkinningError, match="weights sum"):
        skin_vertices([(0, 0, 0)], [{"root": 2.0}],
            {"root": identity_matrix()}, {"root": identity_matrix()})


def test_bind_shape_matrix_is_applied_before_joint_transform():
    assert skin_vertices([(1, 0, 0)], [{"root": 1.0}],
        {"root": identity_matrix()}, {"root": identity_matrix()},
        bind_shape_matrix=translation(2, 0, 0)) == ((3.0, 0.0, 0.0),)
