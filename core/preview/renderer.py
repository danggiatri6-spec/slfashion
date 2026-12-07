"""UV-mapped CPU triangle renderer for the standalone desktop preview."""
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw


def _affine(screen, uv, size):
    (x0,y0),(x1,y1),(x2,y2)=screen
    (u0,v0),(u1,v1),(u2,v2)=uv
    det=(x1-x0)*(y2-y0)-(x2-x0)*(y1-y0)
    if abs(det)<1e-8: return None
    w,h=size
    src=((u0*w,(1-v0)*h),(u1*w,(1-v1)*h),(u2*w,(1-v2)*h))
    (s0,t0),(s1,t1),(s2,t2)=src
    a=((s1-s0)*(y2-y0)-(s2-s0)*(y1-y0))/det
    c=((x1-x0)*(s2-s0)-(x2-x0)*(s1-s0))/det
    b=((t1-t0)*(y2-y0)-(t2-t0)*(y1-y0))/det
    d=((x1-x0)*(t2-t0)-(x2-x0)*(t1-t0))/det
    return a,c,s0-a*x0-c*y0,b,d,t0-b*x0-d*y0


@lru_cache(maxsize=64)
def _load_texture(path):
    return Image.open(path).convert("RGBA")


def make_preview_skin(part, size=256):
    """Synthetic neutral preview material; not a Second Life baked skin."""
    image=Image.new("RGBA",(size,size))
    pixels=image.load()
    seed={"head":0,"upper_body":1,"lower_body":2}.get(part,0)
    for y in range(size):
        for x in range(size):
            shade=((x*17+y*31+seed*47)%19)-9
            pixels[x,y]=(max(0,min(255,202+shade)),max(0,min(255,151+shade)),max(0,min(255,126+shade)),255)
    return image


def render_textured_scene(meshes,width,height,*,yaw,pitch,zoom,project):
    points=[p for mesh,_kind in meshes for p in mesh.render_positions]
    frame=Image.new("RGBA",(width,height),(23,27,34,255))
    if not points: return frame
    projected,depths=project(points,width,height,yaw=yaw,pitch=pitch,zoom=zoom)
    cursor=0
    faces=[]
    for mesh,kind in meshes:
        n=len(mesh.render_positions); xy=projected[cursor:cursor+n]; z=depths[cursor:cursor+n]
        uv_values=dict(mesh.render_texcoords).get(0)
        texture=None
        if kind=="avatar":
            part=mesh.geometry_id.replace("avatar_","")
            texture=make_preview_skin(part)
        elif mesh.material_diffuse_texture:
            texture_path = Path(mesh.material_diffuse_texture).resolve()
            try:
                texture = _load_texture(str(texture_path))
            except (OSError, ValueError) as exc:
                raise ValueError(
                    f"Cannot load diffuse texture for {mesh.geometry_id}: "
                    f"{texture_path} ({exc})"
                ) from exc
        base=(202,151,126,255) if kind=="avatar" else (102,217,168,255)
        factor=mesh.material_diffuse_color
        color=tuple(int(base[i]*factor[i]) for i in range(3))+(255,)
        for tri in mesh.render_triangles:
            if any(i<0 or i>=n for i in tri): continue
            screen=tuple(xy[i] for i in tri)
            uv=tuple(uv_values[i][:2] for i in tri) if uv_values and all(i<len(uv_values) and uv_values[i] is not None for i in tri) else None
            if texture is not None and uv is None:
                raise ValueError(
                    f"{mesh.geometry_id} has a diffuse texture but no complete UV coordinates "
                    "on texture channel 0; the texture cannot be displayed."
                )
            faces.append((sum(z[i] for i in tri)/3,screen,uv,texture,color))
        cursor+=n
    for _depth,screen,uv,texture,color in sorted(faces,key=lambda item:item[0]):
        polygon=[(float(x),float(y)) for x,y in screen]
        if texture is None or uv is None:
            ImageDraw.Draw(frame).polygon(polygon,fill=color)
            continue
        coeff=_affine(screen,uv,texture.size)
        if coeff is None: continue
        left=max(0,int(min(x for x,y in polygon))); top=max(0,int(min(y for x,y in polygon)))
        right=min(width,int(max(x for x,y in polygon))+1); bottom=min(height,int(max(y for x,y in polygon))+1)
        if right<=left or bottom<=top: continue
        patch=texture.transform((right-left,bottom-top),Image.Transform.AFFINE,
            (coeff[0],coeff[1],coeff[0]*left+coeff[1]*top+coeff[2],coeff[3],coeff[4],coeff[3]*left+coeff[4]*top+coeff[5]),
            resample=Image.Resampling.BILINEAR)
        mask=Image.new("L",patch.size,0)
        ImageDraw.Draw(mask).polygon([(x-left,y-top) for x,y in polygon],fill=255)
        frame.alpha_composite(Image.composite(patch,Image.new("RGBA",patch.size,(0,0,0,0)),mask),(left,top))
    return frame
