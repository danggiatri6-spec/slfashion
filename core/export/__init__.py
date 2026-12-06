from .collada_geometry import (
    ColladaGeometryCount, GeometryLimitIssue, parse_collada_geometry_vertex_counts,
    validate_lod_vertex_counts,
)
from .collada_skin import ColladaSkin, parse_collada_skins, validate_skin_geometry_links, collada_skin_to_sl
from .collada_mesh import ColladaMesh, parse_collada_meshes
from core.rigging.skinning import SkinningError, identity_matrix, multiply_matrix, skin_vertices, transform_point

__all__ = [
    "ColladaGeometryCount", "GeometryLimitIssue", "parse_collada_geometry_vertex_counts",
    "validate_lod_vertex_counts", "ColladaSkin", "parse_collada_skins", "validate_skin_geometry_links", "collada_skin_to_sl", "ColladaMesh", "parse_collada_meshes",
    "collada_position_to_sl", "collada_matrix_to_sl", "ColladaAvatar", "ColladaSceneNode", "ColladaSceneInstance", "parse_collada_avatar", "SkinningError", "identity_matrix", "multiply_matrix", "skin_vertices", "transform_point",
]

from .collada_coordinates import collada_position_to_sl, collada_matrix_to_sl

from core.importers.collada_avatar import ColladaAvatar, ColladaSceneNode, ColladaSceneInstance, parse_collada_avatar
