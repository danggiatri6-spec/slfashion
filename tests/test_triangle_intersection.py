import pytest
from core.validation.intersection import validate_triangle_intersections

def run(gv, gf, bv, bf, touching=True):
    return validate_triangle_intersections(gv, gf, bv, bf, include_touching=touching, bvh_leaf_size=1)

def test_non_coplanar_crossing():
    r = run([(0.2,0.2,-1),(0.2,0.2,1),(0.8,0.2,0)], [(0,1,2)],
            [(0,0,0),(1,0,0),(0,1,0)], [(0,1,2)])
    assert r.intersection_pairs == ((0,0),)

def test_separated_triangles():
    r = run([(2,2,1),(3,2,1),(2,3,1)], [(0,1,2)],
            [(0,0,0),(1,0,0),(0,1,0)], [(0,1,2)])
    assert r.passed

def test_coplanar_overlap():
    r = run([(0.2,0.2,0),(1,0.2,0),(0.2,1,0)], [(0,1,2)],
            [(0,0,0),(2,0,0),(0,2,0)], [(0,1,2)])
    assert r.intersection_pairs == ((0,0),)

def test_coplanar_edge_touch_option():
    gv, gf = [(1,0,0),(2,0,0),(1,1,0)], [(0,1,2)]
    bv, bf = [(0,0,0),(1,0,0),(0,1,0)], [(0,1,2)]
    assert run(gv,gf,bv,bf,True).intersection_pairs == ((0,0),)
    assert run(gv,gf,bv,bf,False).passed

def test_degenerate_triangles_are_skipped_and_empty_surface_is_unverifiable():
    r = run([(0,0,0),(1,0,0),(0,1,0)], [(0,1,2)],
            [(0,0,0),(1,0,0),(2,0,0)], [(0,1,2)])
    assert not r.passed
    assert r.tested_garment_triangle_count == 1
    assert r.candidate_pair_count == 0
    assert r.intersection_pairs == ()
    assert "no non-degenerate triangles" in r.issues[0]

def test_bad_indices_and_leaf_size():
    with pytest.raises(ValueError, match="invalid indices"):
        validate_triangle_intersections([(0,0,0)]*3, [(0,1,3)],
                                        [(0,0,0),(1,0,0),(0,1,0)], [(0,1,2)])
    with pytest.raises(ValueError, match="bvh_leaf_size"):
        validate_triangle_intersections([(0,0,0),(1,0,0),(0,1,0)], [(0,1,2)],
                                        [(0,0,0),(1,0,0),(0,1,0)], [(0,1,2)], bvh_leaf_size=0)
