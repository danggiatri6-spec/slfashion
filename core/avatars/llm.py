"""Reader for Linden Binary Mesh (.llm) avatar body assets.

The reader implements the public binary layout used by Second Life Viewer
LLPolyMeshSharedData::loadMesh and LLPolyMorphData::loadBinary. It extracts
base geometry, UVs, triangles and sparse morph deltas without a Blender runtime.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import math
import struct

from core.export.collada_mesh import ColladaMesh

_HEADER = b"Linden Binary Mesh 1.0"
_MAX_VERTICES = 65535
_MAX_FACES = 65535
_MAX_MORPH_VERTICES = 10000


@dataclass(frozen=True)
class LLMorph:
    name: str
    deltas: tuple[tuple[int, tuple[float, float, float]], ...]


@dataclass(frozen=True)
class LindenMesh:
    geometry_id: str
    positions: tuple[tuple[float, float, float], ...]
    normals: tuple[tuple[float, float, float], ...]
    texcoords: tuple[tuple[float, float], ...]
    triangles: tuple[tuple[int, int, int], ...]
    morphs: tuple[LLMorph, ...]
    has_weights: bool
    joint_names: tuple[str, ...]

    def to_collada_mesh(self, morph_weights: dict[str, float] | None = None) -> ColladaMesh:
        """Create a preview mesh, applying selected sparse shape morphs."""
        positions = [list(point) for point in self.positions]
        morph_weights = morph_weights or {}
        morph_map = {morph.name: morph for morph in self.morphs}
        for name, weight in morph_weights.items():
            weight = float(weight)
            if not math.isfinite(weight):
                raise ValueError(f"Non-finite morph weight for {name!r}")
            if abs(weight) <= 1e-12 or name not in morph_map:
                continue
            for index, delta in morph_map[name].deltas:
                for axis in range(3):
                    positions[index][axis] += delta[axis] * weight

        points = tuple(tuple(point) for point in positions)
        uv = tuple(self.texcoords)
        normals = tuple(self.normals)
        return ColladaMesh(
            geometry_id=self.geometry_id,
            positions=points,
            triangles=self.triangles,
            render_positions=points,
            render_triangles=self.triangles,
            render_position_indices=tuple(range(len(points))),
            render_normals=tuple(normals),
            texcoords=((0, "linden-avatar-uv", uv),),
            render_texcoords=((0, uv),),
            unit_meter=1.0,
            up_axis="Z_UP",
        )


def parse_linden_mesh(path: str | Path) -> LindenMesh:
    """Parse one LLM mesh and all its sparse morph targets safely."""
    path = Path(path)
    data = path.read_bytes()
    if len(data) < 128 or not data.startswith(_HEADER):
        raise ValueError(f"{path.name}: not a Linden Binary Mesh 1.0 file")
    offset = 24

    def take(size: int, label: str) -> bytes:
        nonlocal offset
        if size < 0 or offset + size > len(data):
            raise ValueError(f"{path.name}: truncated {label}")
        value = data[offset:offset + size]
        offset += size
        return value

    def unpack(fmt: str, label: str):
        size = struct.calcsize("<" + fmt)
        try:
            return struct.unpack("<" + fmt, take(size, label))
        except struct.error as exc:
            raise ValueError(f"{path.name}: invalid {label}") from exc

    has_weights = bool(unpack("B", "weight flag")[0])
    has_detail_uv = bool(unpack("B", "detail UV flag")[0])
    # The legacy mesh transform is metadata; the vertex coordinates are
    # already expressed in the avatar's Z-up local coordinate space.
    unpack("3f", "mesh position")
    unpack("3f", "mesh rotation")
    unpack("B", "mesh rotation order")
    unpack("3f", "mesh scale")

    vertex_count = unpack("H", "vertex count")[0]
    if not 0 < vertex_count <= _MAX_VERTICES:
        raise ValueError(f"{path.name}: invalid vertex count {vertex_count}")

    def float_records(count: int, stride: int, label: str):
        raw = take(count * stride * 4, label)
        values = struct.unpack("<" + "f" * (count * stride), raw)
        if not all(math.isfinite(value) for value in values):
            raise ValueError(f"{path.name}: non-finite values in {label}")
        return tuple(tuple(values[i * stride:(i + 1) * stride]) for i in range(count))

    positions = float_records(vertex_count, 3, "vertex positions")
    normals = float_records(vertex_count, 3, "vertex normals")
    float_records(vertex_count, 3, "vertex binormals")
    texcoords = float_records(vertex_count, 2, "texture coordinates")
    if has_detail_uv:
        float_records(vertex_count, 2, "detail texture coordinates")
    if has_weights:
        float_records(vertex_count, 1, "legacy vertex weights")

    face_count = unpack("H", "face count")[0]
    if not 0 < face_count <= _MAX_FACES:
        raise ValueError(f"{path.name}: invalid face count {face_count}")
    face_values = unpack("H" * (face_count * 3), "triangle indices")
    triangles = tuple(tuple(face_values[i:i + 3]) for i in range(0, len(face_values), 3))
    if any(index >= vertex_count for tri in triangles for index in tri):
        raise ValueError(f"{path.name}: triangle references an invalid vertex")

    joint_names = ()
    if has_weights:
        joint_count = unpack("H", "skin joint count")[0]
        if joint_count > 256:
            raise ValueError(f"{path.name}: unreasonable skin joint count")
        names = []
        for _ in range(joint_count):
            raw = take(64, "skin joint name")
            names.append(raw.split(b"\0", 1)[0].decode("ascii", errors="strict"))
        joint_names = tuple(names)

    morphs = []
    while True:
        raw_name = take(64, "morph name")
        name = raw_name.split(b"\0", 1)[0].decode("ascii", errors="strict")
        if name == "End Morphs":
            break
        if not name:
            raise ValueError(f"{path.name}: empty morph name")
        morph_count = unpack("i", f"{name} morph count")[0]
        if morph_count < 0 or morph_count > min(vertex_count, _MAX_MORPH_VERTICES):
            raise ValueError(f"{path.name}: invalid {name} morph vertex count")
        deltas = []
        for _ in range(morph_count):
            index = unpack("I", f"{name} vertex index")[0]
            values = unpack("11f", f"{name} morph vertex data")
            if index >= vertex_count or not all(math.isfinite(v) for v in values):
                raise ValueError(f"{path.name}: invalid {name} morph entry")
            deltas.append((index, tuple(values[:3])))
        morphs.append(LLMorph(name, tuple(deltas)))

    # Vertex remaps are used by the viewer for shared LOD vertices. They are
    # not needed for the full-resolution base mesh preview.
    if offset < len(data):
        remap_count = unpack("i", "vertex remap count")[0]
        if remap_count < 0 or remap_count > 1_000_000:
            raise ValueError(f"{path.name}: invalid vertex remap count")
        take(remap_count * 8, "vertex remaps")
    if offset != len(data):
        raise ValueError(f"{path.name}: unexpected trailing binary data")

    return LindenMesh(
        geometry_id=path.stem,
        positions=positions,
        normals=normals,
        texcoords=texcoords,
        triangles=triangles,
        morphs=tuple(morphs),
        has_weights=has_weights,
        joint_names=joint_names,
    )
