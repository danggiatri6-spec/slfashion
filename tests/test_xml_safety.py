import pytest
from core.xml_safe import parse_xml_file

def test_rejects_doctype_and_entity_declarations(tmp_path):
    p=tmp_path/"unsafe.xml"
    p.write_text('<!DOCTYPE x [<!ENTITY a "boom">]><x>&a;</x>',encoding="utf-8")
    with pytest.raises(ValueError,match="DTD and entity"):
        parse_xml_file(p)

def test_enforces_file_size_limit(tmp_path):
    p=tmp_path/"large.xml"; p.write_text("<root/>",encoding="utf-8")
    with pytest.raises(ValueError,match="size limit"):
        parse_xml_file(p,max_bytes=2)
