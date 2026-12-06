from pathlib import Path

import pytest

from core.rigging import WeightTransferError, transfer_skin_weights
from core.skeleton import load_profile

ROOT = Path(__file__).parent.parent


def profile():
    return load_profile(ROOT / "templates" / "skeletons" / "sl-standard.json")


def test_transfer_interpolates_triangle_barycentrically_and_normalizes():
    source = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
    weights = [
        {"mPelvis": 1.0},
        {"mTorso": 1.0},
        {"mHead": 1.0},
    ]
    result = transfer_skin_weights(
        source, [(0, 1, 2)], weights, [(0.25, 0.25, 0.2)], profile()
    )
    got = result.vertices[0]
    assert got == pytest.approx({"mPelvis": 0.5, "mTorso": 0.25, "mHead": 0.25})
    assert sum(got.values()) == pytest.approx(1.0)
    assert result.distances[0] == pytest.approx(0.2)
    assert result.source_triangles == (0,)


def test_transfer_reduces_to_profile_influence_limit():
    source = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
    weights = [
        {"mPelvis": 0.25, "mTorso": 0.25, "mHead": 0.25, "mNeck": 0.25},
        {"mPelvis": 0.25, "mTorso": 0.25, "mHead": 0.25, "mNeck": 0.25},
        {"mPelvis": 0.25, "mTorso": 0.25, "mHead": 0.25, "mNeck": 0.25},
    ]
    result = transfer_skin_weights(source, [(0, 1, 2)], weights, [(0.2, 0.2, 0)], profile())
    assert len(result.vertices[0]) <= profile().max_influences_per_vertex
    assert sum(result.vertices[0].values()) == pytest.approx(1.0)


def test_transfer_rejects_disallowed_collision_bone():
    source = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
    weights = [{"PELVIS": 1.0}, {"PELVIS": 1.0}, {"PELVIS": 1.0}]
    with pytest.raises(WeightTransferError, match="disallowed bone"):
        transfer_skin_weights(source, [(0, 1, 2)], weights, [(0, 0, 0)], profile())


def test_transfer_enforces_max_projection_distance():
    source = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
    weights = [{"mPelvis": 1.0}] * 3
    with pytest.raises(WeightTransferError, match="maximum"):
        transfer_skin_weights(
            source, [(0, 1, 2)], weights, [(0, 0, 10)], profile(), max_distance=0.1
        )
