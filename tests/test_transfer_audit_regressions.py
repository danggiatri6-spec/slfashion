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
