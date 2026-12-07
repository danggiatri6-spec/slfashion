# SLFashion MVP quickstart

1. Install Python 3.10+.
2. Clone the `feat/sl-rag-phase1` branch.
3. Run `python -m pip install -e .`.
4. Run `python -m scripts.slfashion_mvp`.
5. Open a rigged avatar DAE, import a garment DAE, and inspect the combined
   3D wireframe. Drag the left mouse button to orbit; use the mouse wheel to
   zoom; select **Reset View** to restore the camera.
6. Select a garment mesh, adjust per-axis scale/offset and apply the transform.
7. Export a skinned DAE.

Generated weights are a nearest-joint initialization only. Inspect deformation
and validate the exported file in the Second Life toolchain before uploading.
