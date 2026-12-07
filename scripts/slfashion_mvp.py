"""SLFashion MVP desktop app (stdlib Tkinter).

Workflow: import an avatar for reference, import a COLLADA garment mesh,
adjust translation/scale, preview orthographic wireframe, auto-weight and
export a skinned COLLADA scene. The auto-weight stage is an initial heuristic.
"""
from __future__ import annotations

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from dataclasses import replace
from pathlib import Path

from core.export.collada_mesh import parse_collada_meshes
from core.export.collada_writer import write_collada_skinned_scene
from core.importers.collada_avatar import parse_collada_avatar, avatar_validation_report
from core.rigging.autoweight import auto_weight_mesh
from core.export.collada_skin import ColladaSkin
from core.skeleton import load_profile
from core.preview.camera import project_wireframe
from core.resources import resource_path


PROFILE_PATH = resource_path("templates/skeletons/sl-bento.json")


class SLFashionMVP(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("SLFashion MVP")
        self.geometry("1120x760")
        self.minsize(900, 600)
        if not PROFILE_PATH.is_file():
            raise FileNotFoundError(
                "Required Bento skeleton profile was not found. "
                f"Expected bundled resource: {PROFILE_PATH}. "
                "Reinstall or re-extract the complete SLFashion package."
            )
        self.profile = load_profile(PROFILE_PATH)
        self.avatar_meshes = []
        self.garments = []
        self.avatar_path = None
        self.camera_yaw = 0.65
        self.camera_pitch = 0.18
        self.camera_zoom = 1.0
        self._drag_origin = None
        self.scale = [tk.DoubleVar(value=1.0) for _ in range(3)]
        self.offset = [tk.DoubleVar(value=0.0) for _ in range(3)]
        self.status = tk.StringVar(value="Import an avatar reference and a garment COLLADA file.")
        self._build()
        self.bind("<Configure>", lambda _e: self.after_idle(self.draw))

    def _build(self):
        bar = ttk.Frame(self, padding=8)
        bar.pack(fill="x")
        ttk.Button(bar, text="Open Avatar", command=self.open_avatar).pack(side="left", padx=3)
        ttk.Button(bar, text="Import Garment", command=self.open_garment).pack(side="left", padx=3)
        ttk.Button(bar, text="Export Skinned DAE", command=self.export).pack(side="left", padx=3)
        ttk.Button(bar, text="Reset View", command=self.reset_view).pack(side="left", padx=(12, 3))
        ttk.Label(bar, text="Drag to orbit · mouse wheel to zoom").pack(side="left", padx=8)

        body = ttk.Panedwindow(self, orient="horizontal")
        body.pack(fill="both", expand=True, padx=8, pady=4)
        left = ttk.Frame(body, width=270, padding=8)
        right = ttk.Frame(body)
        body.add(left, weight=0)
        body.add(right, weight=1)
        ttk.Label(left, text="Garment meshes", font=("TkDefaultFont", 11, "bold")).pack(anchor="w")
        self.mesh_list = tk.Listbox(left, height=9, exportselection=False)
        self.mesh_list.pack(fill="x", pady=5)
        self.mesh_list.bind("<<ListboxSelect>>", lambda _e: self.draw())
        ttk.Separator(left).pack(fill="x", pady=8)
        ttk.Label(left, text="Transform (SL metres)", font=("TkDefaultFont", 10, "bold")).pack(anchor="w")
        for i, axis in enumerate(("X", "Y", "Z")):
            row = ttk.Frame(left); row.pack(fill="x", pady=2)
            ttk.Label(row, text=f"{axis} scale", width=9).pack(side="left")
            ttk.Entry(row, textvariable=self.scale[i], width=9).pack(side="left")
            ttk.Label(row, text=f"{axis} offset").pack(side="left", padx=(6, 2))
            ttk.Entry(row, textvariable=self.offset[i], width=9).pack(side="left")
        ttk.Button(left, text="Apply transform", command=self.apply_transform).pack(fill="x", pady=8)
        ttk.Label(left, text="MVP notes", font=("TkDefaultFont", 10, "bold")).pack(anchor="w", pady=(10, 3))
        ttk.Label(left, text=(
            "• Preview is a wireframe orthographic view\n"
            "• Auto-weights use nearest-joint distances\n"
            "• Review deformation before uploading\n"
            "• Export contains a profile-derived Bento rig"
        ), justify="left", wraplength=245).pack(anchor="w")
        self.canvas = tk.Canvas(right, background="#171b22", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)
        self.canvas.bind("<ButtonPress-1>", self.start_orbit)
        self.canvas.bind("<B1-Motion>", self.orbit)
        self.canvas.bind("<MouseWheel>", self.zoom_view)
        self.canvas.bind("<Button-4>", lambda _e: self.change_zoom(1.12))
        self.canvas.bind("<Button-5>", lambda _e: self.change_zoom(1 / 1.12))
        ttk.Label(self, textvariable=self.status, relief="sunken", anchor="w", padding=5).pack(fill="x")

    def open_avatar(self):
        path = filedialog.askopenfilename(filetypes=[("COLLADA", "*.dae"), ("All files", "*.*")])
        if not path:
            return
        try:
            avatar = parse_collada_avatar(path, self.profile)
            self.avatar_meshes = [replace(mesh, positions=mesh.sl_positions,
                render_positions=mesh.sl_render_positions, unit_meter=1.0, up_axis="Z_UP")
                for mesh in avatar.meshes]
            self.avatar_path = path
            report = avatar_validation_report(avatar)
            self.status.set(
                f"Avatar loaded: {len(avatar.meshes)} meshes, "
                f"{report['joint_node_count']} joints, {len(avatar.skins)} controllers."
            )
            self.draw()
        except Exception as exc:
            messagebox.showerror("Avatar import failed", str(exc))

    def open_garment(self):
        paths = filedialog.askopenfilenames(filetypes=[("COLLADA", "*.dae"), ("All files", "*.*")])
        if not paths:
            return
        try:
            added = []
            for path in paths:
                for mesh in parse_collada_meshes(path):
                    positions = mesh.sl_positions
                    render_positions = mesh.sl_render_positions
                    normalized = replace(mesh, geometry_id=f"{Path(path).stem}-{mesh.geometry_id}",
                                         positions=positions, render_positions=render_positions,
                                         render_normals=tuple(None for _ in mesh.render_normals),
                                         unit_meter=1.0, up_axis="Z_UP")
                    added.append(normalized)
            if not added:
                raise ValueError("No triangle meshes found in the selected COLLADA file(s).")
            self.garments.extend(added)
            for mesh in added:
                self.mesh_list.insert("end", f"{mesh.geometry_id} ({len(mesh.positions)} verts)")
            self.mesh_list.selection_clear(0, "end")
            self.mesh_list.selection_set(len(self.garments) - len(added))
            self.status.set(f"Imported {len(added)} garment mesh(es).")
            self.draw()
        except Exception as exc:
            messagebox.showerror("Garment import failed", str(exc))

    def _selected_index(self):
        selection = self.mesh_list.curselection()
        return selection[0] if selection else None

    def apply_transform(self):
        index = self._selected_index()
        if index is None:
            messagebox.showinfo("Select mesh", "Select a garment mesh first.")
            return
        try:
            scale = [float(v.get()) for v in self.scale]
            offset = [float(v.get()) for v in self.offset]
            if any(abs(v) < 1e-8 for v in scale):
                raise ValueError("Scale cannot be zero.")
            mesh = self.garments[index]
            def transform(p):
                return tuple(float(p[i]) * scale[i] + offset[i] for i in range(3))
            self.garments[index] = replace(
                mesh,
                positions=tuple(transform(p) for p in mesh.positions),
                render_positions=tuple(transform(p) for p in mesh.render_positions),
                render_normals=tuple(None for _ in mesh.render_normals),
            )
            self.status.set(f"Applied transform to {mesh.geometry_id}.")
            self.draw()
        except Exception as exc:
            messagebox.showerror("Transform failed", str(exc))

    def start_orbit(self, event):
        self._drag_origin = (event.x, event.y)

    def orbit(self, event):
        if self._drag_origin is None:
            return
        old_x, old_y = self._drag_origin
        self.camera_yaw += (event.x - old_x) * 0.009
        self.camera_pitch = max(-1.45, min(1.45,
            self.camera_pitch + (event.y - old_y) * 0.009))
        self._drag_origin = (event.x, event.y)
        self.draw()

    def change_zoom(self, factor):
        self.camera_zoom = max(0.12, min(12.0, self.camera_zoom * factor))
        self.draw()

    def zoom_view(self, event):
        self.change_zoom(1.12 if event.delta > 0 else 1 / 1.12)

    def reset_view(self):
        self.camera_yaw, self.camera_pitch, self.camera_zoom = 0.65, 0.18, 1.0
        self.draw()

    def draw(self):
        if not hasattr(self, "canvas"):
            return
        c = self.canvas
        c.delete("all")
        width, height = max(c.winfo_width(), 100), max(c.winfo_height(), 100)
        all_meshes = [(m, "#637080", "avatar") for m in self.avatar_meshes]
        all_meshes += [(m, "#66d9a8", "garment") for m in self.garments]
        source_points = [p for mesh, _, _ in all_meshes for p in mesh.render_positions]
        if not source_points:
            c.create_text(width/2, height/2,
                text="Import a COLLADA avatar and garment to begin",
                fill="#dce3ec", font=("TkDefaultFont", 15))
            return
        try:
            projected, depths = project_wireframe(
                source_points, width, height, yaw=self.camera_yaw,
                pitch=self.camera_pitch, zoom=self.camera_zoom,
            )
        except ValueError as exc:
            c.create_text(width/2, height/2, text=str(exc), fill="#ff8b8b")
            return
        point_offset = 0
        faces = []
        for mesh, color, kind in all_meshes:
            local_points = projected[point_offset:point_offset + len(mesh.render_positions)]
            local_depths = depths[point_offset:point_offset + len(mesh.render_positions)]
            for triangle in mesh.render_triangles:
                if any(index < 0 or index >= len(local_points) for index in triangle):
                    continue
                face_depth = sum(local_depths[index] for index in triangle) / 3
                faces.append((face_depth, tuple(local_points[index] for index in triangle),
                              color, kind))
            point_offset += len(mesh.render_positions)
        # Painter's order keeps the far faces behind nearer faces.
        for _depth, vertices, color, _kind in sorted(faces, key=lambda item: item[0]):
            coords = [coordinate for point in vertices for coordinate in point]
            c.create_polygon(*coords, fill="", outline=color, width=1)
        c.create_text(12, 12, anchor="nw",
            text="Orbit: drag  |  Zoom: wheel  |  Avatar: grey  |  Garment: mint",
            fill="#dce3ec")

    def export(self):
        if not self.garments:
            messagebox.showinfo("No garment", "Import a garment mesh first.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".dae",
                    filetypes=[("COLLADA", "*.dae")], initialfile="slfashion-garment.dae")
        if not path:
            return
        try:
            skins = []
            for mesh in self.garments:
                weights = auto_weight_mesh(mesh, self.profile,
                    max_influences=self.profile.max_influences_per_vertex)
                skins.append(ColladaSkin(
                    controller_id=mesh.geometry_id + "-skin",
                    source_geometry_id=mesh.geometry_id,
                    joints=tuple(sorted({name for vertex in weights for name, w in vertex.items() if w > 0})),
                    vertices=weights, bind_shape_matrix=None,
                ))
            # Keep controller joint order identical to the generated weight maps.
            normalized = []
            for mesh, skin in zip(self.garments, skins):
                names = tuple(b.name for b in self.profile.bones if b.name in set(skin.joints))
                normalized.append(replace(skin, joints=names))
            write_collada_skinned_scene(path, self.garments, normalized, self.profile,
                                        unit_meter=1.0, up_axis="Z_UP")
            self.status.set(f"Exported {len(self.garments)} skinned mesh(es): {path}")
            messagebox.showinfo("Export complete",
                "COLLADA skinned scene exported. Auto-weights are a starting point; "
                "test deformation and validate in Second Life before upload.")
        except Exception as exc:
            messagebox.showerror("Export failed", str(exc))


def main():
    app = SLFashionMVP()
    app.mainloop()


if __name__ == "__main__":
    main()
