"""BVH-accelerated garment-to-body surface clearance diagnostics."""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite, sqrt
from numbers import Integral
from typing import Sequence

@dataclass(frozen=True)
class SurfaceClearanceReport:
    passed: bool
    sampled_vertex_count: int
    min_clearance: float
    max_penetration_depth: float
    penetrating_vertex_count: int
    below_min_clearance_count: int
    issues: tuple[str, ...]
    nearest_triangle_indices: tuple[int, ...] = ()

@dataclass(frozen=True)
class _Face:
    a: tuple[float,float,float]; b: tuple[float,float,float]; c: tuple[float,float,float]
    normal: tuple[float,float,float]; source_index: int
    bounds_min: tuple[float,float,float]; bounds_max: tuple[float,float,float]
    centroid: tuple[float,float,float]
@dataclass(frozen=True)
class _BVHNode:
    bounds_min: tuple[float,float,float]; bounds_max: tuple[float,float,float]
    faces: tuple[_Face,...]=(); left: _BVHNode|None=None; right: _BVHNode|None=None

def _sub(a,b): return (a[0]-b[0],a[1]-b[1],a[2]-b[2])
def _dot(a,b): return a[0]*b[0]+a[1]*b[1]+a[2]*b[2]
def _cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def _closest_point_triangle(p,a,b,c):
    ab,ac,ap=_sub(b,a),_sub(c,a),_sub(p,a); d1,d2=_dot(ab,ap),_dot(ac,ap)
    if d1<=0 and d2<=0:return a
    bp=_sub(p,b); d3,d4=_dot(ab,bp),_dot(ac,bp)
    if d3>=0 and d4<=d3:return b
    vc=d1*d4-d3*d2
    if vc<=0 and d1>=0 and d3<=0:
        v=d1/(d1-d3); return tuple(a[i]+v*ab[i] for i in range(3))
    cp=_sub(p,c); d5,d6=_dot(ab,cp),_dot(ac,cp)
    if d6>=0 and d5<=d6:return c
    vb=d5*d2-d1*d6
    if vb<=0 and d2>=0 and d6<=0:
        w=d2/(d2-d6); return tuple(a[i]+w*ac[i] for i in range(3))
    va=d3*d6-d5*d4
    if va<=0 and d4-d3>=0 and d5-d6>=0:
        w=(d4-d3)/((d4-d3)+(d5-d6)); return tuple(b[i]+w*(c[i]-b[i]) for i in range(3))
    den=va+vb+vc
    if abs(den)<=1e-30:
        # Degenerate faces are filtered during BVH construction.
        return a
    v,w=vb/den,vc/den
    return tuple(a[i]+ab[i]*v+ac[i]*w for i in range(3))
def _bounds_distance_sq(p,lo,hi):
    return sum((lo[i]-p[i] if p[i]<lo[i] else p[i]-hi[i] if p[i]>hi[i] else 0.)**2 for i in range(3))
def _build_bvh(faces,leaf):
    lo=tuple(min(f.bounds_min[i] for f in faces) for i in range(3)); hi=tuple(max(f.bounds_max[i] for f in faces) for i in range(3))
    if len(faces)<=leaf:return _BVHNode(lo,hi,faces=faces)
    axis=max(range(3),key=lambda i:hi[i]-lo[i]); ordered=sorted(faces,key=lambda f:f.centroid[axis]); mid=len(ordered)//2
    return _BVHNode(lo,hi,left=_build_bvh(tuple(ordered[:mid]),leaf),right=_build_bvh(tuple(ordered[mid:]),leaf))
def _nearest_face(p,node):
    best_d2=float("inf"); best=None
    def visit(current):
        nonlocal best_d2,best
        if _bounds_distance_sq(p,current.bounds_min,current.bounds_max)>best_d2:return
        if current.faces:
            for face in current.faces:
                q=_closest_point_triangle(p,face.a,face.b,face.c); delta=_sub(p,q); d2=_dot(delta,delta)
                if d2<best_d2:best_d2,best=d2,(delta,face.normal,face.source_index)
            return
        children=sorted((x for x in (current.left,current.right) if x is not None),key=lambda x:_bounds_distance_sq(p,x.bounds_min,x.bounds_max))
        for child in children:visit(child)
    visit(node); return best_d2,best

def validate_surface_clearance(garment_vertices: Sequence[Sequence[float]],body_vertices: Sequence[Sequence[float]],
    body_triangles: Sequence[Sequence[int]],*,min_clearance:float=0.,penetration_tolerance:float=1e-6,
    assume_outward_normals:bool=True,bvh_leaf_size:int=8)->SurfaceClearanceReport:
    if not isfinite(min_clearance) or not isfinite(penetration_tolerance) or min_clearance<0 or penetration_tolerance<0:
        raise ValueError("clearance and penetration tolerances must be finite and non-negative")
    if not isinstance(bvh_leaf_size,int) or isinstance(bvh_leaf_size,bool) or bvh_leaf_size<1:raise ValueError("bvh_leaf_size must be a positive integer")
    if not garment_vertices:return SurfaceClearanceReport(False,0,0.,0.,0,0,("garment has no vertices",))
    if not body_vertices or not body_triangles:return SurfaceClearanceReport(False,0,0.,0.,0,0,("body surface is empty",))
    def point3(p,label):
        q=tuple(float(v) for v in p)
        if len(q)!=3 or not all(isfinite(v) for v in q):raise ValueError(f"{label} must contain finite 3D points")
        return q
    garment=tuple(point3(p,"garment vertex") for p in garment_vertices); body=tuple(point3(p,"body vertex") for p in body_vertices)
    faces=[]
    for index,tri in enumerate(body_triangles):
        if len(tri)!=3 or any(isinstance(i,bool) or not isinstance(i,Integral) or i<0 or i>=len(body) for i in tri):raise ValueError(f"body triangle {index} has invalid indices")
        a,b,c=(body[int(i)] for i in tri); ab,ac=_sub(b,a),_sub(c,a); normal=_cross(ab,ac); length=sqrt(_dot(normal,normal))
        if length<=1e-15:continue
        pts=(a,b,c); lo=tuple(min(p[i] for p in pts) for i in range(3)); hi=tuple(max(p[i] for p in pts) for i in range(3)); center=tuple(sum(p[i] for p in pts)/3 for i in range(3))
        faces.append(_Face(a,b,c,tuple(v/length for v in normal),index,lo,hi,center))
    if not faces:raise ValueError("body surface contains no non-degenerate triangles")
    tree=_build_bvh(tuple(faces),bvh_leaf_size); min_dist=float("inf"); max_pen=0.; penetrating=below=0; nearest_indices=[]
    for p in garment:
        d2,nearest=_nearest_face(p,tree); delta,normal,index=nearest; distance=sqrt(d2); nearest_indices.append(index); min_dist=min(min_dist,distance)
        if distance<min_clearance:below+=1
        signed=_dot(delta,normal)
        if assume_outward_normals and signed < -penetration_tolerance:penetrating+=1; max_pen=max(max_pen,-signed)
    issues=[]
    if below:issues.append(f"{below} garment vertices are closer than minimum clearance {min_clearance:.6g}")
    if penetrating:issues.append(f"{penetrating} garment vertices are behind the nearest outward body face")
    return SurfaceClearanceReport(not issues,len(garment),min_dist,max_pen,penetrating,below,tuple(issues),tuple(nearest_indices))
