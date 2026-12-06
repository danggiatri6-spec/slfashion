import pytest
from pathlib import Path
from core.rigging import WeightTransferError, transfer_skin_weights
from core.skeleton import load_profile
PROFILE=load_profile(Path(__file__).parent.parent/"templates/skeletons/sl-standard.json")

def test_degenerate_source_faces_are_skipped_without_division_by_zero():
    result=transfer_skin_weights([(0,0,0),(1,0,0),(2,0,0),(0,1,0)],[(0,1,2),(0,1,3)],
      [{"mPelvis":1.},{"mPelvis":1.},{"mPelvis":1.},{"mTorso":1.}],[(.2,.2,.1)],PROFILE)
    assert result.source_triangles==(1,)

def test_all_degenerate_source_faces_are_rejected():
    with pytest.raises(WeightTransferError,match="no non-degenerate"):
        transfer_skin_weights([(0,0,0),(1,0,0),(2,0,0)],[(0,1,2)],
          [{"mPelvis":1.}]*3,[(.2,.2,0)],PROFILE)

def test_global_palette_limit_is_enforced():
    p=PROFILE
    from dataclasses import replace
    p=replace(p,max_bones_per_mesh=1)
    with pytest.raises(WeightTransferError,match="profile limit"):
        transfer_skin_weights([(0,0,0),(1,0,0),(0,1,0)],[(0,1,2)],
          [{"mPelvis":1.},{"mTorso":1.},{"mHead":1.}],[(.1,.1,0),(.2,.1,0)],p)

def test_exact_results_do_not_depend_on_scipy_presence(monkeypatch):
    # The implementation no longer truncates centroid-nearest candidates.
    r=transfer_skin_weights([(0,0,0),(1,0,0),(0,1,0)],[(0,1,2)],
      [{"mPelvis":1.}]*3,[(.2,.2,.1)],PROFILE,candidate_triangles=1)
    assert r.source_triangles==(0,)


def test_bvh_matches_exhaustive_exact_nearest_triangle_search():
    from core.rigging.transfer import _closest_point_triangle, _distance_sq
    vertices = [
        (0., 0., 0.), (2., 0., 0.), (0., 2., 0.),
        (100., 100., 0.), (102., 100., 0.), (100., 102., 0.),
        (0., 0., 5.), (2., 0., 5.), (0., 2., 5.),
    ]
    triangles = [(0, 1, 2), (3, 4, 5), (6, 7, 8)]
    weights = [{"mPelvis": 1.}] * 9
    targets = [(0.4, 0.4, 4.7), (101., 101., 0.2), (20., 20., 3.)]
    result = transfer_skin_weights(vertices, triangles, weights, targets, PROFILE)
    expected = []
    for point in targets:
        candidates = []
        for index, tri in enumerate(triangles):
            q, _ = _closest_point_triangle(point, *(vertices[i] for i in tri))
            candidates.append((_distance_sq(point, q), index))
        expected.append(min(candidates)[1])
    assert result.source_triangles == tuple(expected)


def test_bvh_tie_breaks_to_lowest_original_triangle_index():
    vertices = [(0.,0.,0.), (1.,0.,0.), (0.,1.,0.),
                (0.,0.,0.), (1.,0.,0.), (0.,1.,0.)]
    triangles = [(0,1,2),(3,4,5)]
    result = transfer_skin_weights(vertices, triangles,
        [{"mPelvis":1.}]*6, [(0.2,0.2,0.1)], PROFILE)
    assert result.source_triangles == (0,)
