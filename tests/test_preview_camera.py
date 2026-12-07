import pytest

from core.preview.camera import project_wireframe


def test_camera_centers_and_fits_geometry():
    points, depths = project_wireframe(
        ((-1, 0, 0), (1, 0, 0), (0, 0, 2)), 800, 600,
        yaw=0, pitch=0, zoom=1,
    )
    assert len(points) == 3
    assert len(depths) == 3
    assert all(36 <= x <= 764 and 36 <= y <= 564 for x, y in points)
    assert sum(x for x, _ in points) / 3 == pytest.approx(400)


def test_camera_zoom_changes_projected_extent():
    pts1, _ = project_wireframe(((0, 0, 0), (1, 0, 0)), 800, 600, yaw=0, pitch=0)
    pts2, _ = project_wireframe(((0, 0, 0), (1, 0, 0)), 800, 600,
                                yaw=0, pitch=0, zoom=2)
    width1 = abs(pts1[1][0] - pts1[0][0])
    width2 = abs(pts2[1][0] - pts2[0][0])
    assert width2 == pytest.approx(width1 * 2)


def test_camera_rejects_invalid_zoom():
    with pytest.raises(ValueError, match="zoom"):
        project_wireframe(((0, 0, 0),), 800, 600, zoom=0)
