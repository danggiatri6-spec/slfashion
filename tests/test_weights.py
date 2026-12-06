from pathlib import Path

from core.skeleton import load_profile
from core.rigging import validate_mesh_weights


PROFILE = Path(__file__).parent.parent / "examples/fixtures/synthetic_standard.json"


def test_valid_vertex_weights():
    profile = load_profile(PROFILE)
    assert validate_mesh_weights([{"mPelvis": 0.25, "mTorso": 0.75}], profile) == []


def test_invalid_weights_are_reported():
    profile = load_profile(PROFILE)
    issues = validate_mesh_weights([
        {"mPelvis": -0.2, "mTorso": 0.2, "mChest": 0.2, "badBone": 0.4},
        {}
    ], profile)
    codes = {issue.code for issue in issues}
    assert {"negative_weight", "unknown_or_disallowed_bone", "weight_sum", "zero_weight_vertex"} <= codes
