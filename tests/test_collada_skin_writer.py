from core.export.collada_mesh import ColladaMesh
from core.export.collada_skin import ColladaSkin, parse_collada_skins
from core.export.collada_writer import serialize_collada_skinned_geometry
from core.skeleton.models import Bone, SkeletonProfile


def _mesh():
    return ColladaMesh(
        "body", ((0., 0., 0.), (1., 0., 0.), (0., 1., 0.)), ((0, 1, 2),),
        ((0., 0., 0.), (1., 0., 0.), (0., 1., 0.)), ((0, 1, 2),),
        (0, 1, 2), (None, None, None), (), (), 1.0, "Z_UP")


def test_skin_controller_roundtrips_joints_weights_and_matrices(tmp_path):
    identity = (1., 0., 0., 0., 0., 1., 0., 0.,
                0., 0., 1., 0., 0., 0., 0., 1.)
    translated = (1., 0., 0., 2., 0., 1., 0., 3.,
                  0., 0., 1., 4., 0., 0., 0., 1.)
    skin = ColladaSkin(
        "body-skin", "body", ("mPelvis", "mTorso"),
        ({"mPelvis": 1.0}, {"mPelvis": 0.25, "mTorso": 0.75}, {"mTorso": 1.0}),
        identity, inverse_bind_matrices=(identity, translated))
    path = tmp_path / "skinned.dae"
    path.write_text(serialize_collada_skinned_geometry([_mesh()], [skin]), encoding="utf-8")
    profile = SkeletonProfile(
        profile_id="test", version="1", label="test",
        bones=(Bone("mPelvis"), Bone("mTorso")),
        max_bones_per_mesh=None,
    )
    parsed = parse_collada_skins(path, profile=profile)
    result = parsed[0]
    assert result.joints == skin.joints
    assert result.vertices == skin.vertices
    assert result.bind_shape_matrix == skin.bind_shape_matrix
    assert result.inverse_bind_matrices == skin.inverse_bind_matrices


def test_skin_writer_rejects_unknown_joint():
    import pytest
    skin = ColladaSkin("bad-skin", "body", ("mPelvis",),
                       ({"mMissing": 1.0}, {}, {}), None)
    with pytest.raises(ValueError, match="undeclared joint"):
        serialize_collada_skinned_geometry([_mesh()], [skin])
