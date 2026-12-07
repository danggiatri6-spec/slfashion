"""Content-aware dispatch for garment files.

File extensions are advisory: OBJ files are sometimes renamed to .dae (or
vice versa). Inspect the file signature before choosing a parser so plain
Wavefront text is never passed to the XML parser.
"""
from __future__ import annotations

from pathlib import Path

from core.export.collada_mesh import parse_collada_meshes
from core.importers.obj import parse_obj_meshes


def detect_garment_format(path: str | Path) -> str:
    path = Path(path)
    try:
        with path.open("rb") as stream:
            sample = stream.read(8192)
    except OSError as exc:
        raise OSError(f"Cannot read garment file {path}: {exc}") from exc

    if not sample:
        raise ValueError(f"{path.name}: file is empty")
    # UTF-8 BOM and leading whitespace are common in exported text files.
    text = sample.decode("utf-8-sig", errors="replace").lstrip()
    upper = text[:2048].upper()
    if "<COLLADA" in upper or upper.startswith("<?XML") or upper.startswith("<COLLADA"):
        return "dae"
    # OBJ is line-oriented text. Recognize common records, comments and
    # exporter metadata; don't treat arbitrary text as a valid OBJ.
    records = {"V", "VT", "VN", "F", "O", "G", "MTLLIB", "USEMTL", "S"}
    for line in text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        token = stripped.split(None, 1)[0].upper()
        if token in records:
            return "obj"
        # Unknown OBJ directives are allowed, but a binary/non-text file is not.
        if len(stripped) > 0 and not stripped.startswith("#"):
            break
    suffix = path.suffix.lower()
    if suffix == ".obj":
        raise ValueError(
            f"{path.name}: extension is .obj but the file does not look like "
            "a Wavefront OBJ text file. Check that you selected the actual .obj file."
        )
    if suffix == ".dae":
        raise ValueError(
            f"{path.name}: extension is .dae but no COLLADA XML signature was found. "
            "This file may be an OBJ renamed to .dae or an unsupported format."
        )
    raise ValueError(
        f"{path.name}: unsupported garment format. Expected a Wavefront OBJ or COLLADA DAE file."
    )


def import_garment_file(path: str | Path):
    """Import a garment using detected content, not a potentially misleading extension."""
    path = Path(path)
    detected = detect_garment_format(path)
    if detected == "obj":
        return parse_obj_meshes(path), detected
    return parse_collada_meshes(path), detected
