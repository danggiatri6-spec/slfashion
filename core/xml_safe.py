"""Bounded XML loading for user-supplied COLLADA and skeleton files."""
from __future__ import annotations
from pathlib import Path
import xml.etree.ElementTree as ET

MAX_XML_BYTES = 64 * 1024 * 1024

def parse_xml_file(path: str | Path, *, max_bytes: int = MAX_XML_BYTES) -> ET.Element:
    source = Path(path)
    size = source.stat().st_size
    if size > max_bytes:
        raise ValueError(f"XML file exceeds size limit ({size} > {max_bytes} bytes)")
    data = source.read_bytes()
    upper = data.upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise ValueError("DTD and entity declarations are not permitted")
    try:
        return ET.fromstring(data)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid XML document: {exc}") from exc
