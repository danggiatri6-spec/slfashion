from types import SimpleNamespace

from core.importers.collada_acceptance import validate_collada_avatar_import


IDENTITY = (
    1., 0., 0., 0.,
    0., 1., 0., 0.,
    0., 0., 1., 0.,
    0., 0., 0., 1.,
)


def _avatar(*, joint_count=2, inverse_bind=True, instances=1, weight_issues=()):
    from core.importers.collada_avatar import ColladaSceneInstance, ColladaSceneNode
    from core.export.collada_mesh import ColladaMesh
    from core.export.collada_skin import ColladaSkin

    names = ("root", "child")[:joint_count]
    nodes = [
        ColladaSceneNode(
            "root-id", "root", "root", "JOINT", (), ("root-id",),
            IDENTITY, IDENTITY,
        )
    ]
    if joint_count > 1:
        nodes.append(ColladaSceneNode(
            "child-id", "child", "child", "JOINT", ("root-id",),
            ("root-id", "child-id"), IDENTITY, IDENTITY,
        ))
    mesh = ColladaMesh(
        "body", ((0., 0., 0.),), (), ((0., 0., 0.),), (), (), (), (),
        (), 1., "Z_UP",
    )
    skin = ColladaSkin(
        "skin", "body", names, ({"root": 1.0},), IDENTITY,
        tuple(weight_issues),
        tuple(IDENTITY for _ in names) if inverse_bind else (),
    )
    scene_instances = tuple(
        ColladaSceneInstance("controller", "skin", ("garment",), IDENTITY, ("root-id",))
        for _ in range(instances)
    )
    return SimpleNamespace(
        meshes=(mesh,), skins=(skin,), nodes=tuple(nodes),
        instances=scene_instances, unit_meter=1., up_axis="Z_UP",
        visual_scene_id="Scene",
    )


def test_acceptance_passes_consistent_multi_joint_controller():
    report = validate_collada_avatar_import(_avatar())
    assert report["status"] == "passed_consistency_checks"
    assert report["ready_for_preview"] is True
    assert report["absolute_bind_pose_verified"] is False


def test_acceptance_marks_single_joint_palette_inconclusive():
    report = validate_collada_avatar_import(_avatar(joint_count=1))
    assert report["status"] == "inconclusive"
    assert report["ready_for_preview"] is False


def test_acceptance_fails_controller_without_scene_instance():
    report = validate_collada_avatar_import(_avatar(instances=0))
    assert report["status"] == "failed"
    assert "controller_has_no_active_scene_instance" in report["hard_failures"][0]


def test_acceptance_fails_missing_inverse_bind_matrices():
    report = validate_collada_avatar_import(_avatar(inverse_bind=False))
    assert report["status"] == "failed"
    assert "inverse_bind_matrix_count_mismatch" in report["hard_failures"][0]
