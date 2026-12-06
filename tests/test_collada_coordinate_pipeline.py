import pytest

from core.export.collada_mesh import ColladaMesh
from core.export.collada_skin import ColladaSkin, collada_skin_to_sl
from core.export.collada_coordinates import collada_matrix_to_sl


def _mesh():
    return ColladaMesh(
        "g", ((1.0, 2.0, 3.0),), (), ((1.0, 2.0, 3.0),), (),
        (0,), (None,), (), (), 0.01, "Y_UP"
    )


def test_mesh_exposes_sl_positions_without_mutating_source_data():
    mesh = _mesh()
    assert mesh.positions == ((1.0, 2.0, 3.0),)
    assert mesh.sl_positions[0] == pytest.approx((0.01, -0.03, 0.02))
    assert mesh.sl_render_positions[0] == pytest.approx((0.01, -0.03, 0.02))


def test_skin_conversion_converts_bind_shape_and_inverse_bind_matrices():
    translated = (1., 0., 0., 2., 0., 1., 0., 3.,
                  0., 0., 1., 4., 0., 0., 0., 1.)
    skin = ColladaSkin("c", "g", ("root",), ({"root": 1.0},),
                       translated, (), (translated,))
    converted = collada_skin_to_sl(skin, unit_meter=0.01, up_axis="Y_UP")
    expected = collada_matrix_to_sl(translated, unit_meter=0.01, up_axis="Y_UP")
    assert converted.bind_shape_matrix == pytest.approx(expected)
    assert converted.inverse_bind_matrices[0] == pytest.approx(expected)
    assert skin.bind_shape_matrix == translated
    assert skin.inverse_bind_matrices[0] == translated
    assert converted.joints == skin.joints
    assert converted.vertices == skin.vertices


def test_skin_conversion_preserves_none_bind_shape_and_empty_inverse_bind():
    skin = ColladaSkin("c", "g", (), (), None)
    converted = collada_skin_to_sl(skin, up_axis="Z_UP")
    assert converted.bind_shape_matrix is None
    assert converted.inverse_bind_matrices == ()
