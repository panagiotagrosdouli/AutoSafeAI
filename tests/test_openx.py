"""Artificial XML fixtures test code paths, not empirical outcomes."""
import pytest
from autosafe.openx import extract_tracks

def test_missing_trajectories(tmp_path):
    p=tmp_path/"empty.xosc"
    p.write_text("<OpenSCENARIO/>")
    with pytest.raises(ValueError,match="No supported"):
        extract_tracks(p)

def test_reject_doctype(tmp_path):
    p=tmp_path/"unsafe.xosc"
    p.write_text('<!DOCTYPE OpenSCENARIO><OpenSCENARIO/>')
    with pytest.raises(ValueError,match="DOCTYPE"):
        extract_tracks(p)
