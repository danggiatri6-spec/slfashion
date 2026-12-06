import pytest

from core.rigging.skinning import identity_matrix
from core.skeleton.models import Bone, SkeletonProfile
from core.validation.deformation import validate_deformation_suite


def simple_profile():
    return SkeletonProfile("validation", "1", "validation", (Bone("root"),))


def test_neutral_deformation_report_has_zero_displacement():
    report = validate_deformation_suite(
        [(0, 0, 0), (1, 0, 0)], [{"root": 1.0}, {"root": 1.0}],
        simple_profile(), {"root": identity_matrix()}, pose_names=("neutral",))
    assert report.passed
    assert len(report.poses) == 1
    assert report.poses[0].max_displacement == pytest.approx(0)
    assert report.poses[0].bounds_min == (0, 0, 0)
    assert report.poses[0].bounds_max == (1, 0, 0)


def test_empty_mesh_is_rejected():
    report = validate_deformation_suite([], [], simple_profile(), {"root": identity_matrix()})
    assert not report.passed
    assert "mesh has no vertices" in report.issues[0]


def test_mismatched_vertex_weight_counts_are_rejected():
    report = validate_deformation_suite([(0, 0, 0)], [], simple_profile(), {"root": identity_matrix()})
    assert not report.passed
    assert "counts must match" in report.issues[0]


def test_displacement_threshold_is_reported():
    translation = (1,0,0,2, 0,1,0,0, 0,0,1,0, 0,0,0,1)
    report = validate_deformation_suite(
        [(0, 0, 0)], [{"root": 1.0}], simple_profile(),
        {"root": identity_matrix()}, pose_names=("neutral",),
        bind_shape_matrix=translation, max_displacement_limit=1.0)
    assert not report.passed
    assert "exceeds limit" in report.issues[0]
