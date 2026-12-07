"""COLLADA 1.4 mesh reader preserving geometric and render-vertex topology."""
from __future__ import annotations
from dataclasses import dataclass
from math import isfinite
from pathlib import Path
from core.xml_safe import parse_xml_file
from .collada_coordinates import collada_position_to_sl

@dataclass(frozen=True)
class ColladaMesh:
    geometry_id: str
    positions: tuple[tuple[float, float, float], ...]
    triangles: tuple[tuple[int, int, int], ...]
    render_positions: tuple[tuple[float, float, float], ...]
    render_triangles: tuple[tuple[int, int, int], ...]
    render_position_indices: tuple[int, ...]
    render_normals: tuple[tuple[float, ...] | None, ...]
    texcoords: tuple[tuple[int, str, tuple[tuple[float, ...], ...]], ...]
    render_texcoords: tuple[tuple[int, tuple[tuple[float, ...] | None, ...]], ...]
    unit_meter: float
    up_axis: str
    material_name: str | None = None
    material_diffuse_color: tuple[float, float, float, float] = (1.0, 1.0, 1.0, 1.0)
    material_diffuse_texture: str | None = None

    @property
    def sl_positions(self) -> tuple[tuple[float, float, float], ...]:
        """Positions converted to SL Z-up metres; source positions stay unchanged."""
        return tuple(collada_position_to_sl(p, unit_meter=self.unit_meter, up_axis=self.up_axis)
                     for p in self.positions)

    @property
    def sl_render_positions(self) -> tuple[tuple[float, float, float], ...]:
        """Render-vertex positions converted to SL Z-up metres."""
        return tuple(collada_position_to_sl(p, unit_meter=self.unit_meter, up_axis=self.up_axis)
                     for p in self.render_positions)

def _local(tag): return tag.rsplit("}",1)[-1]
def _children(node,name): return [e for e in node if _local(e.tag)==name]

def _float_source(source):
    array=next((e for e in source if _local(e.tag)=="float_array"),None)
    if array is None: raise ValueError(f"Source {source.get('id')} has no float_array")
    try: values=[float(v) for v in (array.text or "").split()]
    except ValueError as exc: raise ValueError(f"Source {source.get('id')} has invalid float data") from exc
    if not all(isfinite(v) for v in values): raise ValueError(f"Source {source.get('id')} contains non-finite values")
    accessor=next((e for e in source.iter() if _local(e.tag)=="accessor"),None)
    stride=int(accessor.get("stride","1")) if accessor is not None else 1
    offset=int(accessor.get("offset","0")) if accessor is not None else 0
    if stride<1 or offset<0:
        raise ValueError("Invalid source accessor stride/offset")
    count=int(accessor.get("count",str(max(0,(len(values)-offset)//stride)))) if accessor is not None else len(values)
    if int(array.get("count",str(len(values)))) != len(values):
        raise ValueError("float_array declared count does not match its data")
    if count<0 or offset+count*stride>len(values):
        raise ValueError(f"Source {source.get('id')} has invalid accessor bounds")
    return tuple(tuple(values[offset+i*stride:offset+(i+1)*stride]) for i in range(count))

def _newell(points):
    n=[0.,0.,0.]
    for i,p in enumerate(points):
        q=points[(i+1)%len(points)]
        n[0]+=(p[1]-q[1])*(p[2]+q[2]); n[1]+=(p[2]-q[2])*(p[0]+q[0]); n[2]+=(p[0]-q[0])*(p[1]+q[1])
    return n

def _triangulate_polygon(position_indices,positions):
    """Ear clipping; returns local corner indices, not position indices."""
    if len(position_indices)<3: raise ValueError("polylist polygon has fewer than three vertices")
    pts=[positions[i] for i in position_indices]; normal=_newell(pts)
    axis=max(range(3),key=lambda i:abs(normal[i]))
    if abs(normal[axis])<1e-14: raise ValueError("polylist contains a degenerate polygon")
    axes=[i for i in range(3) if i!=axis]; points=[(p[axes[0]],p[axes[1]]) for p in pts]
    area=sum(points[i][0]*points[(i+1)%len(points)][1]-points[(i+1)%len(points)][0]*points[i][1] for i in range(len(points)))
    if abs(area)<1e-14: raise ValueError("polylist contains a degenerate polygon")
    orient=1. if area>0 else -1.
    def cross2(a,b,c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def inside(p,a,b,c):
        return all(orient*x>=-1e-12 for x in (cross2(a,b,p),cross2(b,c,p),cross2(c,a,p)))
    remaining=list(range(len(pts))); result=[]
    while len(remaining)>3:
        ear=None
        for j,cur in enumerate(remaining):
            prev,nxt=remaining[j-1],remaining[(j+1)%len(remaining)]
            a,b,c=points[prev],points[cur],points[nxt]
            if orient*cross2(a,b,c)<=1e-12: continue
            if any(inside(points[k],a,b,c) for k in remaining if k not in (prev,cur,nxt)): continue
            ear=(j,(prev,cur,nxt)); break
        if ear is None: raise ValueError("polylist polygon is self-intersecting or cannot be triangulated")
        result.append(ear[1]); del remaining[ear[0]]
    result.append(tuple(remaining))
    return result

def parse_collada_meshes(path: str | Path) -> list[ColladaMesh]:
    root=parse_xml_file(path)
    asset=next((e for e in root if _local(e.tag)=="asset"),None); unit=1.0; up="Y_UP"
    if asset is not None:
        u=next((e for e in asset if _local(e.tag)=="unit"),None)
        a=next((e for e in asset if _local(e.tag)=="up_axis"),None)
        if u is not None: unit=float(u.get("meter","1"))
        if a is not None: up=(a.text or "").strip()
    if not isfinite(unit) or unit<=0: raise ValueError("COLLADA asset unit must be finite and positive")
    if up not in {"X_UP","Y_UP","Z_UP"}: raise ValueError(f"Unsupported COLLADA up_axis {up!r}")
    results=[]
    for geometry in (e for e in root.iter() if _local(e.tag)=="geometry"):
        mesh=next((e for e in _children(geometry,"mesh")),None)
        if mesh is None: continue
        sources={e.get("id"):e for e in _children(mesh,"source") if e.get("id")}
        vertices=next(iter(_children(mesh,"vertices")),None)
        if vertices is None: raise ValueError(f"Geometry {geometry.get('id')} has no vertices")
        vpos=next((i for i in _children(vertices,"input") if i.get("semantic")=="POSITION"),None)
        if vpos is None: raise ValueError(f"Geometry {geometry.get('id')} has no POSITION input")
        pos_sid=(vpos.get("source") or "").lstrip("#")
        if pos_sid not in sources: raise ValueError("vertices references missing POSITION source")
        pos_records=_float_source(sources[pos_sid])
        if any(len(r)<3 for r in pos_records): raise ValueError("POSITION accessor stride must be at least 3")
        positions=tuple(tuple(r[:3]) for r in pos_records)
        normal_sources={}; uv_sources={}; render_map={}; render_pos=[]; render_norm=[]; render_uv={}
        render_tris=[]; geom_tris=[]; uv_sets=set()
        for child in mesh:
            if _local(child.tag) in {"lines", "linestrips", "trifans", "tristrips"}:
                raise ValueError(f"Unsupported COLLADA primitive <{_local(child.tag)}>")
        for primitive in (e for e in mesh if _local(e.tag) in {"triangles", "polylist", "polygons"}):
            parsed=[]; offsets=[]
            for inp in _children(primitive,"input"):
                sem=inp.get("semantic"); off=int(inp.get("offset","0")); sid=(inp.get("source") or "").lstrip("#")
                if off<0: raise ValueError("primitive input offsets must be non-negative")
                offsets.append(off)
                if sem=="VERTEX":
                    if sid!=vertices.get("id"): raise ValueError("primitive VERTEX references unknown vertices element")
                    for nested in _children(vertices,"input"):
                        nested_sem=nested.get("semantic"); nested_sid=(nested.get("source") or "").lstrip("#")
                        if nested_sem=="POSITION":
                            if nested_sid!=pos_sid: raise ValueError("vertices POSITION source changed unexpectedly")
                            parsed.append(("POSITION",off,nested_sid,None))
                        elif nested_sem=="NORMAL":
                            if nested_sid not in sources: raise ValueError("vertices references missing NORMAL source")
                            normal_sources[nested_sid]=_float_source(sources[nested_sid])
                            parsed.append(("NORMAL",off,nested_sid,None))
                        elif nested_sem=="TEXCOORD":
                            if nested_sid not in sources: raise ValueError("vertices references missing TEXCOORD source")
                            nested_set=int(nested.get("set","0"))
                            uv_sources[(nested_set,nested_sid)]=_float_source(sources[nested_sid])
                            uv_sets.add(nested_set); parsed.append(("TEXCOORD",off,nested_sid,nested_set))
                elif sem=="NORMAL":
                    if sid not in sources: raise ValueError("primitive references missing NORMAL source")
                    normal_sources[sid]=_float_source(sources[sid]); parsed.append((sem,off,sid,None))
                elif sem=="TEXCOORD":
                    if sid not in sources: raise ValueError("primitive references missing TEXCOORD source")
                    set_id=int(inp.get("set","0")); uv_sources[(set_id,sid)]=_float_source(sources[sid])
                    uv_sets.add(set_id); parsed.append((sem,off,sid,set_id))
            if not any(x[0]=="POSITION" for x in parsed): raise ValueError("primitive requires VERTEX input")
            stride=max(offsets,default=-1)+1
            if _local(primitive.tag) == "polygons" and _children(primitive, "ph"):
                raise ValueError("COLLADA polygons with <ph> holes are not supported; triangulate holes before import")
            pnodes=_children(primitive,"p")
            if not pnodes: raise ValueError("primitive has no p index list")
            if stride < 1: raise ValueError("primitive input stride must be positive")
            if _local(primitive.tag) == "triangles":
                raw_text = " ".join(p.text or "" for p in pnodes)
                try: raw = [int(v) for v in raw_text.split()]
                except ValueError as exc: raise ValueError("primitive contains invalid indices") from exc
                if len(raw) % stride: raise ValueError("primitive index count is not divisible by input stride")
                rows=[raw[i:i+stride] for i in range(0,len(raw),stride)]
                count=int(primitive.get("count","-1"))
                if count<0 or len(rows)!=count*3: raise ValueError("triangles count does not match index data")
                polys=[rows[i:i+3] for i in range(0,len(rows),3)]
            elif _local(primitive.tag) == "polylist":
                if len(pnodes) != 1: raise ValueError("polylist must contain exactly one p index list")
                try: raw=[int(v) for v in (pnodes[0].text or "").split()]
                except ValueError as exc: raise ValueError("primitive contains invalid indices") from exc
                if len(raw)%stride: raise ValueError("primitive index count is not divisible by input stride")
                rows=[raw[i:i+stride] for i in range(0,len(raw),stride)]
                vnode=next(iter(_children(primitive,"vcount")),None)
                if vnode is None: raise ValueError("polylist has no vcount")
                try: counts=[int(v) for v in (vnode.text or "").split()]
                except ValueError as exc: raise ValueError("polylist contains invalid vcount data") from exc
                if any(n<3 for n in counts) or sum(counts)!=len(rows): raise ValueError("polylist vcount does not match index data")
                polys=[]; cursor=0
                for n in counts: polys.append(rows[cursor:cursor+n]); cursor+=n
            else:
                polys = []
                for pnode in pnodes:
                    try: raw=[int(v) for v in (pnode.text or "").split()]
                    except ValueError as exc: raise ValueError("polygons primitive contains invalid indices") from exc
                    if len(raw)%stride: raise ValueError("polygon index count is not divisible by input stride")
                    rows=[raw[i:i+stride] for i in range(0,len(raw),stride)]
                    if len(rows)<3: raise ValueError("polygons primitive contains a polygon with fewer than three vertices")
                    polys.append(rows)
                declared=int(primitive.get("count", str(len(polys))))
                if declared != len(polys): raise ValueError("polygons count does not match its p elements")
            poff=next(off for sem,off,_,_ in parsed if sem=="POSITION")
            for poly in polys:
                pidx=[r[poff] for r in poly]
                if any(i<0 or i>=len(positions) for i in pidx): raise ValueError("POSITION index out of range")
                local_tris=[(0,1,2)] if len(poly)==3 else _triangulate_polygon(pidx,positions)
                for local_tri in local_tris:
                    render_tri=[]
                    for ci in local_tri:
                        row=poly[ci]; pindex=row[poff]; normal_value=None; uv_values={}
                        for sem,off,sid,set_id in parsed:
                            idx=row[off]
                            if sem=="POSITION":
                                continue
                            elif sem=="NORMAL":
                                recs=normal_sources[sid]
                                if idx<0 or idx>=len(recs): raise ValueError("NORMAL index out of range")
                                normal_value=recs[idx]
                            elif sem=="TEXCOORD":
                                recs=uv_sources[(set_id,sid)]
                                if idx<0 or idx>=len(recs): raise ValueError("TEXCOORD index out of range")
                                uv_values[set_id]=recs[idx]
                        key=(pindex,normal_value,tuple(sorted(uv_values.items())))
                        if key not in render_map:
                            rid=len(render_pos); render_map[key]=rid; render_pos.append(positions[pindex]); render_norm.append(normal_value)
                            for set_id in sorted(uv_sets): render_uv.setdefault(set_id,[]).append(uv_values.get(set_id))
                        render_tri.append(render_map[key])
                    render_tris.append(tuple(render_tri)); geom_tris.append(tuple(pidx[i] for i in local_tri))
        texcoords=tuple((set_id,source_id,records) for (set_id,source_id),records in sorted(uv_sources.items()))
        results.append(ColladaMesh(geometry.get("id",""),positions,tuple(geom_tris),tuple(render_pos),tuple(render_tris),
            tuple(next(k[0] for k,v in render_map.items() if v==i) for i in range(len(render_pos))),
            tuple(render_norm),texcoords,tuple((sid,tuple(vals)) for sid,vals in sorted(render_uv.items())),unit,up))
    return results
