from __future__ import annotations

import struct

import pytest

from core.avatars import load_builtin_avatar
from core.avatars.llm import parse_linden_mesh


def _llm_fixture() -> bytes:
    data = bytearray(24)
    data[:22] = b"Linden Binary Mesh 1.0"
    data.extend(struct.pack("<BB3f3fB3fH",
        0, 0, 0.0, 9.0, 0.0, 0.0, 0.0, 0.0, 0, 1.0, 1.0, 1.0, 3))
    data.extend(struct.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0))
    data.extend(struct.pack("<9f", 0, 0, 1, 0, 0, 1, 0, 0, 1))
    data.extend(struct.pack("<9f", 1, 0, 0, 1, 0, 0, 1, 0, 0))
    data.extend(struct.pack("<6f", 0, 0, 1, 0, 0, 1))
    data.extend(struct.pack("<H3H", 1, 0, 1, 2))
    data.extend(b"Male_Torso".ljust(64, b"\0"))
    data.extend(struct.pack("<i", 1))
    data.extend(struct.pack("<I11f", 1, .25, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0))
    data.extend(b"End Morphs".ljust(64, b"\0"))
    data.extend(struct.pack("<i", 0))
    return bytes(data)


def test_parse_linden_binary_mesh_and_apply_gender_morph(tmp_path):
    path = tmp_path / "avatar_upper_body.llm"
    path.write_bytes(_llm_fixture())
    mesh = parse_linden_mesh(path)
    assert len(mesh.positions) == 3
    assert mesh.triangles == ((0, 1, 2),)
    assert mesh.morphs[0].name == "Male_Torso"

    female = mesh.to_collada_mesh()
    male = mesh.to_collada_mesh({"Male_Torso": 1.0})
    assert female.positions[1][0] == pytest.approx(1.0)
    assert male.positions[1][0] == pytest.approx(1.25)
    assert male.render_texcoords[0][1][2] == pytest.approx((0.0, 1.0))


def test_reject_invalid_header(tmp_path):
    path = tmp_path / "bad.llm"
    path.write_bytes(b"not an llm")
    with pytest.raises(ValueError, match="Linden Binary Mesh"):
        parse_linden_mesh(path)


def test_bundled_native_male_and_female_avatar_meshes_load():
    female = load_builtin_avatar("female")
    male = load_builtin_avatar("male")
    assert len(female) == len(male) == 3
    assert [len(mesh.positions) for mesh in female] == [1132, 2211, 977]
    assert [len(mesh.triangles) for mesh in female] == [1844, 3688, 1654]
    assert female[0].positions != male[0].positions
    assert female[1].positions != male[1].positions
    assert female[2].positions != male[2].positions
