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

def test_obj_mtl_texture_is_visible_in_rendered_preview(tmp_path):
    from PIL import Image
    from core.importers.dispatch import import_garment_file
    from core.preview.renderer import render_textured_scene

    texture_path = tmp_path / "fabric.png"
    Image.new("RGBA", (8, 8), (240, 12, 24, 255)).save(texture_path)
    (tmp_path / "fabric.mtl").write_text(
        "newmtl Fabric\\nKd 1 1 1\\nmap_Kd fabric.png\\n",
        encoding="utf-8",
    )
    obj_path = tmp_path / "shirt.obj"
    obj_path.write_text(
        "mtllib fabric.mtl\\n"
        "o Shirt\\n"
        "v 0 0 0\\nv 1 0 0\\nv 0 1 0\\n"
        "vt 0 0\\nvt 1 0\\nvt 0 1\\n"
        "usemtl Fabric\\nf 1/1 2/2 3/3\\n",
        encoding="utf-8",
    )

    meshes, detected_format = import_garment_file(obj_path)
    assert detected_format == "obj"
    assert len(meshes) == 1
    mesh = meshes[0]
    assert mesh.material_diffuse_texture == str(texture_path.resolve())

    def fixed_projection(points, width, height, **_kwargs):
        return (((2, 2), (29, 2), (2, 29)), (0.0, 0.0, 0.0))

    frame = render_textured_scene(
        [(mesh, "garment")], 32, 32,
        yaw=0.0, pitch=0.0, zoom=1.0, project=fixed_projection,
    )
    # This pixel lies inside the triangle and must sample the MTL texture.
    assert frame.getpixel((8, 8)) == (240, 12, 24, 255)
