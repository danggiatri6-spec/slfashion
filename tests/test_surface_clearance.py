import pytest

from core.validation.clearance import validate_surface_clearance


BODY = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
# Winding gives +Z outward normal.
FACES = [(0, 1, 2)]


def test_garment_outside_body_has_positive_clearance():
    report = validate_surface_clearance([(0.2, 0.2, 0.1)], BODY, FACES, min_clearance=0.05)
    assert report.passed
    assert report.min_clearance == pytest.approx(0.1)
    assert report.penetrating_vertex_count == 0


def test_garment_vertex_behind_outward_body_face_is_penetration():
    report = validate_surface_clearance([(0.2, 0.2, -0.03)], BODY, FACES)
    assert not report.passed
    assert report.penetrating_vertex_count == 1
    assert report.max_penetration_depth == pytest.approx(0.03)


def test_clearance_threshold_is_reported():
    report = validate_surface_clearance([(0.2, 0.2, 0.01)], BODY, FACES, min_clearance=0.02)
    assert not report.passed
    assert report.below_min_clearance_count == 1


def test_unsigned_mode_does_not_assume_face_winding():
    report = validate_surface_clearance([(0.2, 0.2, -0.03)], BODY, FACES,
                                         assume_outward_normals=False)
    assert report.passed
    assert report.penetrating_vertex_count == 0


def test_invalid_face_index_is_rejected():
    with pytest.raises(ValueError, match="invalid indices"):
        validate_surface_clearance([(0, 0, 1)], BODY, [(0, 1, 9)])
