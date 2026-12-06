"""BVH broad-phase and SAT narrow-phase triangle intersection checks."""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite,sqrt
from numbers import Integral
from typing import Sequence
Vec3=tuple[float,float,float]
@dataclass(frozen=True)
class TriangleIntersectionReport:
    passed:bool; tested_garment_triangle_count:int; candidate_pair_count:int
    intersection_pairs:tuple[tuple[int,int],...]; issues:tuple[str,...]
@dataclass(frozen=True)
class _Triangle:
    points:tuple[Vec3,Vec3,Vec3]; source_index:int; lo:Vec3; hi:Vec3; centroid:Vec3
@dataclass(frozen=True)
class _Node:
    lo:Vec3; hi:Vec3; triangles:tuple[_Triangle,...]=(); left:_Node|None=None; right:_Node|None=None
def _sub(a,b):return(a[0]-b[0],a[1]-b[1],a[2]-b[2])
def _dot(a,b):return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def _cross(a,b):return(a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def _length(v):return sqrt(_dot(v,v))
def _overlap(alo,ahi,blo,bhi,eps):return all(alo[i]<=bhi[i]+eps and blo[i]<=ahi[i]+eps for i in range(3))
def _triangles(vertices,faces,label):
    points=[]
    for i,p in enumerate(vertices):
        q=tuple(float(v) for v in p)
        if len(q)!=3 or not all(isfinite(v) for v in q):raise ValueError(f"{label} vertex {i} must be a finite 3D point")
        points.append(q)
    result=[]
    for i,face in enumerate(faces):
        if len(face)!=3 or any(isinstance(v,bool) or not isinstance(v,Integral) or v<0 or v>=len(points) for v in face):raise ValueError(f"{label} triangle {i} has invalid indices")
        tri=tuple(points[int(v)] for v in face)
        if _length(_cross(_sub(tri[1],tri[0]),_sub(tri[2],tri[0])))<=1e-15:continue
        lo=tuple(min(p[k] for p in tri) for k in range(3)); hi=tuple(max(p[k] for p in tri) for k in range(3)); center=tuple(sum(p[k] for p in tri)/3 for k in range(3))
        result.append(_Triangle(tri,i,lo,hi,center))
    return tuple(result)
def _build(items,leaf):
    lo=tuple(min(t.lo[i] for t in items) for i in range(3)); hi=tuple(max(t.hi[i] for t in items) for i in range(3))
    if len(items)<=leaf:return _Node(lo,hi,triangles=items)
    axis=max(range(3),key=lambda i:hi[i]-lo[i]); ordered=sorted(items,key=lambda t:t.centroid[axis]); mid=len(ordered)//2
    return _Node(lo,hi,left=_build(tuple(ordered[:mid]),leaf),right=_build(tuple(ordered[mid:]),leaf))
def _query(node,lo,hi,eps,found):
    if not _overlap(node.lo,node.hi,lo,hi,eps):return
    if node.triangles:
        found.extend(t for t in node.triangles if _overlap(t.lo,t.hi,lo,hi,eps)); return
    if node.left:_query(node.left,lo,hi,eps,found)
    if node.right:_query(node.right,lo,hi,eps,found)
def _separated(a,b,axis,eps,include_touching):
    length=_length(axis)
    if length<=1e-14:return False
    axis=tuple(v/length for v in axis); pa=[_dot(p,axis) for p in a]; pb=[_dot(p,axis) for p in b]
    overlap=min(max(pa),max(pb))-max(min(pa),min(pb))
    return overlap < -eps if include_touching else overlap <= eps
def _intersects(a,b,eps,include_touching):
    ae=tuple(_sub(a[(i+1)%3],a[i]) for i in range(3)); be=tuple(_sub(b[(i+1)%3],b[i]) for i in range(3))
    an=_cross(ae[0],_sub(a[2],a[0])); bn=_cross(be[0],_sub(b[2],b[0]))
    coplanar=_length(_cross(an,bn))<=eps*max(_length(an)*_length(bn),1.0) and abs(_dot(_sub(b[0],a[0]),an))<=eps*max(_length(an),1.0)
    if coplanar:
        # For coplanar faces, their common plane normal has zero thickness by
        # definition. Test only in-plane edge normals so area overlap survives
        # include_touching=False while edge/point-only contacts are excluded.
        axes=[_cross(an,e) for e in ae+be]
    else:
        axes=[an,bn]+[_cross(x,y) for x in ae for y in be]
    return not any(_separated(a,b,axis,eps,include_touching) for axis in axes)
def validate_triangle_intersections(garment_vertices:Sequence[Sequence[float]],garment_triangles:Sequence[Sequence[int]],
    body_vertices:Sequence[Sequence[float]],body_triangles:Sequence[Sequence[int]],*,epsilon:float=1e-9,
    include_touching:bool=True,bvh_leaf_size:int=8)->TriangleIntersectionReport:
    if epsilon<0 or not isfinite(epsilon):raise ValueError("epsilon must be finite and non-negative")
    if not isinstance(bvh_leaf_size,int) or isinstance(bvh_leaf_size,bool) or bvh_leaf_size<1:raise ValueError("bvh_leaf_size must be a positive integer")
    garment=_triangles(garment_vertices,garment_triangles,"garment"); body=_triangles(body_vertices,body_triangles,"body")
    if not garment or not body:return TriangleIntersectionReport(False,len(garment),0,(),("garment or body has no non-degenerate triangles",))
    tree=_build(body,bvh_leaf_size); pairs=[]; candidates=0
    for g in garment:
        nearby=[]; _query(tree,g.lo,g.hi,epsilon,nearby); candidates+=len(nearby)
        for b in nearby:
            if _intersects(g.points,b.points,epsilon,include_touching):pairs.append((g.source_index,b.source_index))
    pairs.sort(); issues=(f"{len(pairs)} garment/body triangle pairs intersect",) if pairs else ()
    return TriangleIntersectionReport(not pairs,len(garment),candidates,tuple(pairs),issues)
