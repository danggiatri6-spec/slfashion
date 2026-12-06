import pytest

from core.validation.clearance import validate_surface_clearance

BODY = [
    (0, 0, 0), (1, 0, 0), (0, 1, 0),
    (3, 0, 0), (4, 0, 0), (3, 1, 0),
    (0, 0, 2), (1, 0, 2), (0, 1, 2),
]
FACES = [(0, 1, 2), (3, 4, 5), (6, 7, 8)]


def test_nearest_triangle_is_found_across_bvh_branches():
    report = validate_surface_clearance([(0.2, 0.2, 2.1)], BODY, FACES, bvh_leaf_size=1)
    assert report.nearest_triangle_indices == (2,)
    assert report.min_clearance == pytest.approx(0.1)


def test_bvh_leaf_size_does_not_change_exact_result():
    point = [(3.2, 0.2, 0.15)]
    small = validate_surface_clearance(point, BODY, FACES, bvh_leaf_size=1)
    large = validate_surface_clearance(point, BODY, FACES, bvh_leaf_size=16)
    assert small.min_clearance == pytest.approx(large.min_clearance)
    assert small.nearest_triangle_indices == large.nearest_triangle_indices == (1,)


def test_garment_outside_body_has_positive_clearance():
    report = validate_surface_clearance([(0.2, 0.2, 0.1)], BODY[:3], [FACES[0]], min_clearance=0.05)
    assert report.passed
    assert report.min_clearance == pytest.approx(0.1)
    assert report.penetrating_vertex_count == 0


def test_garment_vertex_behind_outward_body_face_is_penetration():
    report = validate_surface_clearance([(0.2, 0.2, -0.03)], BODY[:3], [FACES[0]])
    assert not report.passed
    assert report.penetrating_vertex_count == 1
    assert report.max_penetration_depth == pytest.approx(0.03)


def test_clearance_threshold_is_reported():
    report = validate_surface_clearance([(0.2, 0.2, 0.01)], BODY[:3], [FACES[0]], min_clearance=0.02)
    assert not report.passed
    assert report.below_min_clearance_count == 1


def test_unsigned_mode_does_not_assume_face_winding():
    report = validate_surface_clearance([(0.2, 0.2, -0.03)], BODY[:3], [FACES[0]],
                                         assume_outward_normals=False)
    assert report.passed
    assert report.penetrating_vertex_count == 0


def test_invalid_face_index_is_rejected():
    with pytest.raises(ValueError, match="invalid indices"):
        validate_surface_clearance([(0, 0, 1)], BODY, [(0, 1, 99)])


def test_invalid_bvh_leaf_size_is_rejected():
    with pytest.raises(ValueError, match="bvh_leaf_size"):
        validate_surface_clearance([(0, 0, 1)], BODY[:3], [FACES[0]], bvh_leaf_size=0)
