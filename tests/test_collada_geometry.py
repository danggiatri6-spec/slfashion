from pathlib import Path

from core.export.collada_geometry import (
    parse_collada_geometry_vertex_counts, validate_lod_vertex_counts,
)


def test_collada_geometry_reads_position_accessor_count(tmp_path: Path):
    dae = """<COLLADA><library_geometries><geometry id="shirt-lod0"><mesh>
      <source id="positions"><float_array id="p" count="9">0 0 0 1 0 0 0 1 0</float_array>
        <technique_common><accessor source="#p" count="3" stride="3"/></technique_common></source>
      <vertices id="vertices"><input semantic="POSITION" source="#positions"/></vertices>
      <triangles count="1"><input semantic="VERTEX" source="#vertices" offset="0"/><p>0 1 2</p></triangles>
    </mesh></geometry></library_geometries></COLLADA>"""
    path = tmp_path / "geometry.dae"
    path.write_text(dae, encoding="utf-8")
    counts = parse_collada_geometry_vertex_counts(path)
    assert [(item.geometry_id, item.vertex_count) for item in counts] == [("shirt-lod0", 3)]
    assert validate_lod_vertex_counts(counts, max_vertices_per_lod=3) == []


def test_lod_vertex_limit_is_per_geometry():
    from core.export.collada_geometry import ColladaGeometryCount
    issues = validate_lod_vertex_counts([ColladaGeometryCount("lod0", 65537)])
    assert len(issues) == 1
    assert issues[0].code == "lod_vertex_limit"
