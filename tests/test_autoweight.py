from types import SimpleNamespace

import pytest

from core.rigging.autoweight import auto_weight_mesh
from core.skeleton import Bone, SkeletonProfile


@pytest.fixture
def profile():
    identity = {"rotation": (0, 0, 0), "scale": (1, 1, 1)}
    return SkeletonProfile(
        "test", "1", "test",
        (Bone("root", position=(0, 0, 0), **identity),
         Bone("upper", "root", position=(0, 0, 1), **identity),
         Bone("hand", "upper", position=(0, 0, 1), **identity)),
        max_bones_per_mesh=3, max_influences_per_vertex=2,
        allowed_bones=frozenset({"root", "upper", "hand"}),
    )


def test_auto_weights_are_normalized_and_limited(profile):
    mesh = SimpleNamespace(positions=((0, 0, 0.9), (0, 0, 1.8)))
    weights = auto_weight_mesh(mesh, profile, max_influences=2)
    assert len(weights) == 2
    assert all(len(item) <= 2 for item in weights)
    assert all(sum(item.values()) == pytest.approx(1.0) for item in weights)
    assert weights[0]["upper"] > weights[0]["root"]


def test_auto_weights_reject_invalid_parameters(profile):
    mesh = SimpleNamespace(positions=((0, 0, 0),))
    with pytest.raises(ValueError, match="max_influences"):
        auto_weight_mesh(mesh, profile, max_influences=0)
