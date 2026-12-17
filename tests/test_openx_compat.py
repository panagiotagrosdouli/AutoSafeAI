from autosafe.openx_compat import convert
import pytest

def test_no_overwrite(tmp_path):
    p=tmp_path/"source.xosc"
    p.write_text("unchanged")
    with pytest.raises(ValueError,match="never overwrite"):
        convert(p,p,tmp_path/"schema.xsd",tmp_path/"report.json")
    assert p.read_text()=="unchanged"
