"""COLLADA 1.4 mesh geometry reader with per-corner attribute preservation.

Geometry positions and render vertices are intentionally separate: UV/normal
seams may duplicate render vertices while sharing a geometric position.
"""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from core.xml_safe import parse_xml_file

@dataclass(frozen=True)
class ColladaMesh:
    geometry_id: str
    positions: tuple[tuple[float, float, float], ...]
    triangles: tuple[tuple[int, int, int], ...]
    render_positions: tuple[tuple[float, float, float], ...]
    render_triangles: tuple[tuple[int, int, int], ...]
    render_position_indices: tuple[int, ...]
    normals: tuple[tuple[float, float, float], ...]
    render_normals: tuple[int, ...]
    texcoords: tuple[tuple[int, tuple[tuple[float, ...], ...]], ...]
    render_texcoords: tuple[tuple[int, tuple[int, ...]], ...]
    unit_meter: float
    up_axis: str

def _local(tag):
    return tag.rsplit("}", 1)[-1]

def _children(node, name):
    return [child for child in node if _local(child.tag) == name]

def _float_source(source):
    array=next((e for e in source if _local(e.tag)=="float_array"),None)
    if array is None: raise ValueError(f"Source {source.get('id')} has no float_array")
    try: values=[float(v) for v in (array.text or "").split()]
    except ValueError as exc: raise ValueError(f"Source {source.get('id')} has invalid float data") from exc
    if not all(isfinite(v) for v in values): raise ValueError(f"Source {source.get('id')} contains non-finite values")
    accessor=next((e for e in source.iter() if _local(e.tag)=="accessor"),None)
    stride=int(accessor.get("stride","1")) if accessor is not None else 1
    offset=int(accessor.get("offset","0")) if accessor is not None else 0
    count=int(accessor.get("count",str(max(0,(len(values)-offset)//stride)))) if accessor is not None else len(values)
    if stride<1 or offset<0 or count<0 or offset+count*stride>len(values):
        raise ValueError(f"Source {source.get('id')} has invalid accessor bounds")
    return tuple(tuple(values[offset+i*stride:offset+(i+1)*stride]) for i in range(count))

def _cross(a,b): return (a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0])
def _sub(a,b): return tuple(a[i]-b[i] for i in range(3))

def _triangulate_polygon(indices, positions):
    """Ear-clip a simple planar polygon using its dominant normal projection."""
    if len(indices)<3: raise ValueError("polylist polygon has fewer than three vertices")
    pts=[positions[i] for i in indices]
    normal=(0.,0.,0.)
    for i,p in enumerate(pts):
        q=pts[(i+1)%len(pts)]
        normal=(normal[0]+(p[1]-q[1])*(p[2]+q[2]),
                normal[1]+(p[2]-q[2])*(p[0]+q[0]),
                normal[2]+(p[0]-q[0])*(p[1]+q[1]))
    axis=max(range(3),key=lambda i:abs(normal[i]))
    if abs(normal[axis])<1e-14: raise ValueError("polylist contains a degenerate polygon")
    axes=[i for i in range(3) if i!=axis]
    points=[(p[axes[0]],p[axes[1]]) for p in pts]
    area=sum(points[i][0]*points[(i+1)%len(points)][1]-points[(i+1)%len(points)][0]*points[i][1] for i in range(len(points)))
    if abs(area)<1e-14: raise ValueError("polylist contains a degenerate polygon")
    orient=1. if area>0 else -1.
    def cross2(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def inside(p,a,b,c):
        x=orient*cross2(a,b,p); y=orient*cross2(b,c,p); z=orient*cross2(c,a,p)
        return x>=-1e-12 and y>=-1e-12 and z>=-1e-12
    remaining=list(range(len(indices))); output=[]
    guard=0
    while len(remaining)>3:
        found=False
        for j,current in enumerate(remaining):
            prev=remaining[j-1]; nxt=remaining[(j+1)%len(remaining)]
            a,b,c=points[prev],points[current],points[nxt]
            if orient*cross2(a,b,c)<=1e-12: continue
            if any(inside(points[k],a,b,c) for k in remaining if k not in (prev,current,nxt)): continue
            output.append((indices[prev],indices[current],indices[nxt]))
            del remaining[j]; found=True; break
        guard+=1
        if not found or guard>len(indices)*len(indices):
            raise ValueError("polylist polygon is self-intersecting or cannot be triangulated")
    output.append(tuple(indices[i] for i in remaining))
    return output

def parse_collada_meshes(path: str | Path) -> list[ColladaMesh]:
    root=parse_xml_file(path)
    asset=next((e for e in root if _local(e.tag)=="asset"),None)
    unit=1.0; up="Y_UP"
    if asset is not None:
        unit_node=next((e for e in asset if _local(e.tag)=="unit"),None)
        if unit_node is not None: unit=float(unit_node.get("meter","1"))
        up_node=next((e for e in asset if _local(e.tag)=="up_axis"),None)
        if up_node is not None: up=(up_node.text or "").strip()
    if not isfinite(unit) or unit<=0: raise ValueError("COLLADA asset unit must be finite and positive")
    if up not in {"X_UP","Y_UP","Z_UP"}: raise ValueError(f"Unsupported COLLADA up_axis {up!r}")
    result=[]
    for geometry in (e for e in root.iter() if _local(e.tag)=="geometry"):
        mesh=next((e for e in geometry if _local(e.tag)=="mesh"),None)
        if mesh is None: continue
        sources={e.get("id"):e for e in _children(mesh,"source") if e.get("id")}
        vertices_node=next((e for e in _children(mesh,"vertices")),None)
        if vertices_node is None: raise ValueError(f"Geometry {geometry.get('id')} has no vertices")
        vertex_inputs=_children(vertices_node,"input")
        pos_input=next((i for i in vertex_inputs if i.get("semantic")=="POSITION"),None)
        if pos_input is None: raise ValueError(f"Geometry {geometry.get('id')} has no POSITION input")
        pos_id=(pos_input.get("source") or "").lstrip("#")
        if pos_id not in sources: raise ValueError("VERTEX references missing POSITION source")
        pos_records=_float_source(sources[pos_id])
        if any(len(row)<3 for row in pos_records): raise ValueError("POSITION accessor stride must be at least 3")
        positions=tuple(tuple(row[:3]) for row in pos_records)
        normal_records={}; uv_records={}
        for sid,source in sources.items():
            name=next((e.get("semantic") for e in _children(source,"technique_common")),None)
        corners=[]; polygons=[]
        for primitive in [e for e in mesh if _local(e.tag) in {"triangles","polylist"}]:
            inputs=_children(primitive,"input")
            if not inputs: raise ValueError("COLLADA primitive has no inputs")
            offsets=[int(i.get("offset","0")) for i in inputs]
            if any(o<0 for o in offsets): raise ValueError("primitive input offsets must be non-negative")
            stride=max(offsets)+1
            parsed=[]
            for inp in inputs:
                semantic=inp.get("semantic"); source_id=(inp.get("source") or "").lstrip("#")
                if semantic=="VERTEX":
                    if source_id!=vertices_node.get("id"): raise ValueError("primitive VERTEX input references unknown vertices element")
                    parsed.append((semantic,int(inp.get("offset","0")),None,None))
                elif semantic in {"NORMAL","TEXCOORD"}:
                    if source_id not in sources: raise ValueError(f"primitive references missing {semantic} source")
                    records=_float_source(sources[source_id])
                    if semantic=="NORMAL": normal_records[source_id]=records
                    else: uv_records[(int(inp.get("set","0")),source_id)]=records
                    parsed.append((semantic,int(inp.get("offset","0")),source_id,int(inp.get("set","0"))))
            pnode=next((e for e in _children(primitive,"p")),None)
            if pnode is None: raise ValueError("COLLADA primitive has no p index list")
            try: raw=[int(v) for v in (pnode.text or "").split()]
            except ValueError as exc: raise ValueError("COLLADA primitive contains invalid indices") from exc
            if len(raw)%stride: raise ValueError("COLLADA primitive index count is not divisible by input stride")
            rows=[raw[i:i+stride] for i in range(0,len(raw),stride)]
            if _local(primitive.tag)=="triangles":
                count=int(primitive.get("count","-1"))
                if count<0 or len(rows)!=count*3: raise ValueError("triangles count does not match index data")
                polygons.extend([rows[i:i+3] for i in range(0,len(rows),3)])
            else:
                counts=[int(v) for v in (next((e for e in _children(primitive,"vcount")),None).text or "").split()]
                if any(n<3 for n in counts) or sum(counts)!=len(rows): raise ValueError("polylist vcount does not match index data")
                cursor=0
                for n in counts: polygons.append(rows[cursor:cursor+n]); cursor+=n
            for polygon in polygons[-(len(rows)//3 if _local(primitive.tag)=="triangles" else len(counts)):]:
                pass
            # Convert each polygon's corner rows to triangles using POSITION indices.
            polygon_rows = ([rows[i:i+3] for i in range(0,len(rows),3)] if _local(primitive.tag)=="triangles" else [])
            if _local(primitive.tag)=="polylist":
                polygon_rows=[]; cursor=0
                for n in counts: polygon_rows.append(rows[cursor:cursor+n]); cursor+=n
            for poly in polygon_rows:
                pos_offset=next((off for sem,off,_,_ in parsed if sem=="VERTEX"),None)
                if pos_offset is None: raise ValueError("primitive requires VERTEX input")
                pidx=[row[pos_offset] for row in poly]
                if any(i<0 or i>=len(positions) for i in pidx): raise ValueError("POSITION index out of range")
                tri_indices=[(0,1,2)] if len(poly)==3 else [(pidx.index(a),pidx.index(b),pidx.index(c)) for a,b,c in _triangulate_polygon(pidx,positions)]
                for tri in tri_indices:
                    for ci in tri: corners.append((poly[ci],parsed))
        # Build seam-preserving render vertices keyed by all corner attributes.
        render_map={}; render_positions=[]; render_pos_ids=[]; render_normals=[]; render_uv={}; render_triangles=[]
        all_uv_sets=sorted({set_id for set_id,_ in uv_records})
        for corner_rows,parsed in corners:
            key_parts=[]; pos_index=None; normal_index=-1; uv_indices={}
            for sem,offset,sid,set_id in parsed:
                idx=corner_rows[offset]
                if sem=="VERTEX": pos_index=idx
                elif sem=="NORMAL":
                    if idx<0 or idx>=len(normal_records[sid]): raise ValueError("NORMAL index out of range")
                    normal_index=idx
                elif sem=="TEXCOORD":
                    if idx<0 or idx>=len(uv_records[(set_id,sid)]): raise ValueError("TEXCOORD index out of range")
                    uv_indices[set_id]=idx
            if pos_index is None or pos_index<0 or pos_index>=len(positions): raise ValueError("POSITION index out of range")
            key=(pos_index,normal_index,tuple(sorted(uv_indices.items())))
            if key not in render_map:
                rid=len(render_positions); render_map[key]=rid
                render_positions.append(positions[pos_index]); render_pos_ids.append(pos_index); render_normals.append(normal_index)
                for set_id in all_uv_sets: render_uv.setdefault(set_id,[]).append(uv_indices.get(set_id,-1))
            render_triangles.append(render_map[key])
        triangles=tuple(tuple(render_pos_ids[render_triangles[i+j]] for j in range(3)) for i in range(0,len(render_triangles),3))
        result.append(ColladaMesh(geometry.get("id",""),positions,triangles,tuple(render_positions),
            tuple(tuple(render_triangles[i+j] for j in range(3)) for i in range(0,len(render_triangles),3)),
            tuple(render_pos_ids),(),tuple(render_normals),
            tuple((set_id,()) for set_id in all_uv_sets),
            tuple((set_id,tuple(values)) for set_id,values in sorted(render_uv.items())),unit,up))
    return result
