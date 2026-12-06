"""Exact surface-based skin-weight transfer from a rigged body to a garment.

A dependency-free branch-and-bound BVH finds the globally nearest triangle;
it does not truncate candidates by centroid distance. candidate_triangles
remains as a compatibility argument and has no effect on geometric results.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite, sqrt
from numbers import Integral
from typing import Mapping, Sequence
from core.skeleton.models import SkeletonProfile

Vec3 = Sequence[float]
Triangle = tuple[int, int, int]
WeightMap = Mapping[str, float]

class WeightTransferError(ValueError):
    """Raised when source geometry or a target projection is invalid."""

@dataclass(frozen=True)
class WeightTransferResult:
    vertices: tuple[dict[str, float], ...]
    distances: tuple[float, ...]
    source_triangles: tuple[int, ...]

def _sub(a, b): return (a[0]-b[0], a[1]-b[1], a[2]-b[2])
def _dot(a, b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]

def _closest_point_triangle(p, a, b, c):
    """Return closest point and barycentric coordinates; handles degeneracy."""
    ab, ac = _sub(b,a), _sub(c,a)
    normal = _cross(ab, ac)
    if _dot(normal, normal) <= 1e-30:
        candidates = []
        for x, y, wa, wb in ((a,b,(1,0,0),(0,1,0)), (b,c,(0,1,0),(0,0,1)), (c,a,(0,0,1),(1,0,0))):
            edge = _sub(y,x); denom = _dot(edge,edge)
            t = 0.0 if denom <= 1e-30 else max(0.0,min(1.0,_dot(_sub(p,x),edge)/denom))
            q = tuple(x[i]+t*edge[i] for i in range(3))
            bary = tuple(wa[i]*(1-t)+wb[i]*t for i in range(3))
            candidates.append((sum((p[i]-q[i])**2 for i in range(3)),q,bary))
        _,q,bary=min(candidates,key=lambda item:item[0])
        return q,bary
    ap = _sub(p,a); d1,d2=_dot(ab,ap),_dot(ac,ap)
    if d1<=0 and d2<=0: return tuple(a),(1.,0.,0.)
    bp=_sub(p,b); d3,d4=_dot(ab,bp),_dot(ac,bp)
    if d3>=0 and d4<=d3: return tuple(b),(0.,1.,0.)
    vc=d1*d4-d3*d2
    if vc<=0 and d1>=0 and d3<=0:
        v=d1/(d1-d3); return tuple(a[i]+v*ab[i] for i in range(3)),(1-v,v,0.)
    cp=_sub(p,c); d5,d6=_dot(ab,cp),_dot(ac,cp)
    if d6>=0 and d5<=d6: return tuple(c),(0.,0.,1.)
    vb=d5*d2-d1*d6
    if vb<=0 and d2>=0 and d6<=0:
        w=d2/(d2-d6); return tuple(a[i]+w*ac[i] for i in range(3)),(1-w,0.,w)
    va=d3*d6-d5*d4
    if va<=0 and d4-d3>=0 and d5-d6>=0:
        den=(d4-d3)+(d5-d6); w=(d4-d3)/den
        return tuple(b[i]+w*(c[i]-b[i]) for i in range(3)),(0.,1-w,w)
    den=va+vb+vc
    if abs(den)<=1e-30:
        return _closest_point_triangle(p,a,b,c)  # guarded by degenerate normal above
    v,w=vb/den,vc/den
    return tuple(a[i]+ab[i]*v+ac[i]*w for i in range(3)),(1-v-w,v,w)

def _cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def _distance_sq(a,b): return sum((a[i]-b[i])**2 for i in range(3))

@dataclass(frozen=True)
class _TransferFace:
    index: int
    triangle: Triangle
    a: tuple[float, float, float]
    b: tuple[float, float, float]
    c: tuple[float, float, float]
    bounds_min: tuple[float, float, float]
    bounds_max: tuple[float, float, float]
    centroid: tuple[float, float, float]

@dataclass(frozen=True)
class _TransferBVHNode:
    bounds_min: tuple[float, float, float]
    bounds_max: tuple[float, float, float]
    faces: tuple[_TransferFace, ...] = ()
    left: "_TransferBVHNode | None" = None
    right: "_TransferBVHNode | None" = None

def _point_aabb_distance_sq(point, lo, hi):
    return sum((lo[i]-point[i] if point[i]<lo[i] else point[i]-hi[i] if point[i]>hi[i] else 0.0)**2 for i in range(3))

def _build_transfer_bvh(faces, leaf_size=8):
    lo=tuple(min(face.bounds_min[i] for face in faces) for i in range(3))
    hi=tuple(max(face.bounds_max[i] for face in faces) for i in range(3))
    if len(faces)<=leaf_size:
        return _TransferBVHNode(lo,hi,faces=tuple(faces))
    axis=max(range(3),key=lambda i:hi[i]-lo[i])
    ordered=sorted(faces,key=lambda face:face.centroid[axis])
    middle=len(ordered)//2
    return _TransferBVHNode(lo,hi,
        left=_build_transfer_bvh(tuple(ordered[:middle]),leaf_size),
        right=_build_transfer_bvh(tuple(ordered[middle:]),leaf_size))

def _nearest_transfer_triangle(point, root):
    """Exact branch-and-bound nearest triangle query; returns d2, face, barycentrics."""
    best_d2=float("inf")
    best=None
    def visit(node):
        nonlocal best_d2,best
        if _point_aabb_distance_sq(point,node.bounds_min,node.bounds_max)>best_d2:
            return
        if node.faces:
            for face in node.faces:
                closest,bary=_closest_point_triangle(point,face.a,face.b,face.c)
                d2=_distance_sq(point,closest)
                if d2<best_d2 or (d2==best_d2 and (best is None or face.index<best[0].index)):
                    best_d2=d2
                    best=(face,bary)
            return
        children=[child for child in (node.left,node.right) if child is not None]
        children.sort(key=lambda child:_point_aabb_distance_sq(point,child.bounds_min,child.bounds_max))
        for child in children:
            if _point_aabb_distance_sq(point,child.bounds_min,child.bounds_max)<=best_d2:
                visit(child)
    visit(root)
    return best_d2,best

def _validate_inputs(source_vertices, source_triangles, source_weights, target_vertices, profile):
    if len(source_vertices)!=len(source_weights): raise WeightTransferError("source vertex and weight counts differ")
    if not source_vertices or not source_triangles: raise WeightTransferError("source surface must contain vertices and triangles")
    if not target_vertices: raise WeightTransferError("target mesh has no vertices")
    for i,p in enumerate((*source_vertices,*target_vertices)):
        if len(p)!=3 or not all(isfinite(float(x)) for x in p): raise WeightTransferError(f"vertex {i} is not a finite 3D point")
    permitted=profile.allowed_bones or profile.animation_bones
    for vi,weights in enumerate(source_weights):
        if not weights: raise WeightTransferError(f"source vertex {vi} has no skin weights")
        for bone,weight in weights.items():
            value=float(weight)
            if bone not in permitted: raise WeightTransferError(f"source vertex {vi} uses disallowed bone '{bone}'")
            if not isfinite(value) or value<0: raise WeightTransferError(f"source vertex {vi} has invalid weight for '{bone}'")
    for ti,tri in enumerate(source_triangles):
        if len(tri)!=3 or any(isinstance(i,bool) or not isinstance(i,Integral) or i<0 or i>=len(source_vertices) for i in tri):
            raise WeightTransferError(f"source triangle {ti} has an invalid vertex index")

def transfer_skin_weights(source_vertices: Sequence[Vec3], source_triangles: Sequence[Triangle],
    source_weights: Sequence[WeightMap], target_vertices: Sequence[Vec3], profile: SkeletonProfile, *,
    candidate_triangles: int=32, max_distance: float|None=None, min_weight: float=1e-8) -> WeightTransferResult:
    """Transfer weights with exact closest-triangle projection and barycentric interpolation."""
    _validate_inputs(source_vertices,source_triangles,source_weights,target_vertices,profile)
    if candidate_triangles<1: raise ValueError("candidate_triangles must be >= 1")
    if max_distance is not None and (not isfinite(max_distance) or max_distance<0): raise ValueError("max_distance must be finite and >= 0")
    if not isfinite(min_weight) or min_weight<0: raise ValueError("min_weight must be finite and >= 0")
    valid=[]
    for index,tri in enumerate(source_triangles):
        a,b,c=(tuple(float(x) for x in source_vertices[int(i)]) for i in tri)
        cross=_cross(_sub(b,a),_sub(c,a))
        if _dot(cross,cross)>1e-30:
            points=(a,b,c)
            valid.append(_TransferFace(index,tuple(int(i) for i in tri),a,b,c,
                tuple(min(p[axis] for p in points) for axis in range(3)),
                tuple(max(p[axis] for p in points) for axis in range(3)),
                tuple(sum(p[axis] for p in points)/3.0 for axis in range(3))))
    if not valid: raise WeightTransferError("source surface contains no non-degenerate triangles")
    tree=_build_transfer_bvh(tuple(valid))
    permitted=profile.allowed_bones or profile.animation_bones
    limit=profile.max_influences_per_vertex
    if limit<1: raise WeightTransferError("profile influence limit must be >= 1")
    output=[]; distances=[]; selected=[]
    for target_index,point in enumerate(target_vertices):
        d2,nearest=_nearest_transfer_triangle(point,tree)
        face,bary=nearest
        triangle_index,tri=face.index,face.triangle
        distance=sqrt(d2)
        if max_distance is not None and distance>max_distance:
            raise WeightTransferError(f"target vertex {target_index} is {distance:.6g} units from source surface (maximum {max_distance:.6g})")
        blended={}
        for source_index,factor in zip(tri,bary):
            for bone,weight in source_weights[int(source_index)].items():
                blended[bone]=blended.get(bone,0.)+float(weight)*factor
        ranked=sorted(((b,w) for b,w in blended.items() if b in permitted and w>min_weight),key=lambda x:(-x[1],x[0]))[:limit]
        total=sum(w for _,w in ranked)
        if total<=0: raise WeightTransferError(f"target vertex {target_index} received no valid influences")
        output.append({b:w/total for b,w in ranked}); distances.append(distance); selected.append(triangle_index)
    palette=set().union(*(set(vertex) for vertex in output))
    if profile.max_bones_per_mesh is not None and len(palette)>profile.max_bones_per_mesh:
        raise WeightTransferError(f"transferred mesh uses {len(palette)} bones; profile limit is {profile.max_bones_per_mesh}")
    return WeightTransferResult(tuple(output),tuple(distances),tuple(selected))
