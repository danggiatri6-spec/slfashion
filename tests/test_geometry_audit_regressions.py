import pytest
from core.validation.intersection import validate_triangle_intersections

def test_coplanar_area_overlap_is_detected_when_touching_is_excluded():
    r=validate_triangle_intersections([(0.2,.2,0),(1,.2,0),(.2,1,0)],[(0,1,2)],
      [(0,0,0),(2,0,0),(0,2,0)],[(0,1,2)],include_touching=False)
    assert r.intersection_pairs==((0,0),)

def test_coplanar_edge_contact_is_excluded_when_touching_is_excluded():
    r=validate_triangle_intersections([(1,0,0),(2,0,0),(1,1,0)],[(0,1,2)],
      [(0,0,0),(1,0,0),(0,1,0)],[(0,1,2)],include_touching=False)
    assert r.passed

def test_clearance_rejects_nan_thresholds():
    from core.validation.clearance import validate_surface_clearance
    with pytest.raises(ValueError,match="finite"):
      validate_surface_clearance([(0,0,1)],[(0,0,0),(1,0,0),(0,1,0)],[(0,1,2)],min_clearance=float("nan"))
