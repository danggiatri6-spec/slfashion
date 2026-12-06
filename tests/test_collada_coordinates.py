import pytest
from core.export.collada_coordinates import collada_position_to_sl, collada_matrix_to_sl

def test_position_conversion_to_sl_z_up_metres():
    assert collada_position_to_sl((1,2,3),unit_meter=0.01,up_axis="Y_UP") == pytest.approx((0.01,-0.03,0.02))
    assert collada_position_to_sl((1,2,3),up_axis="X_UP") == pytest.approx((-3,2,1))
    assert collada_position_to_sl((1,2,3),up_axis="Z_UP") == pytest.approx((1,2,3))

def test_matrix_conversion_conjugates_basis_and_scales_translation():
    matrix=(1,0,0,2, 0,1,0,3, 0,0,1,4, 0,0,0,1)
    converted=collada_matrix_to_sl(matrix,unit_meter=0.01,up_axis="Y_UP")
    assert converted[3] == pytest.approx(0.02)
    assert converted[7] == pytest.approx(-0.04)
    assert converted[11] == pytest.approx(0.03)

def test_coordinate_conversion_rejects_invalid_units_and_axes():
    with pytest.raises(ValueError): collada_position_to_sl((0,0,0),unit_meter=0)
    with pytest.raises(ValueError): collada_position_to_sl((0,0,0),up_axis="Q_UP")
