import pytest
from core.preview.renderer import _affine, _load_texture


def test_affine_maps_screen_triangle_to_uv_pixels():
    screen=((10,20),(110,20),(10,120))
    uv=((0.0,1.0),(1.0,1.0),(0.0,0.0))
    a,c,e,b,d,f=_affine(screen,uv,(256,128))
    for (x,y),(u,v) in zip(screen,uv):
        assert a*x+c*y+e == pytest.approx(u*256)
        assert b*x+d*y+f == pytest.approx((1-v)*128)


def test_affine_rejects_degenerate_triangle():
    assert _affine(((0,0),(1,1),(2,2)),((0,0),(1,0),(0,1)),(16,16)) is None


def test_texture_loader_does_not_silently_accept_invalid_image(tmp_path):
    path = tmp_path / "broken.png"
    path.write_bytes(b"not an image")
    with pytest.raises(OSError):
        _load_texture(str(path))
