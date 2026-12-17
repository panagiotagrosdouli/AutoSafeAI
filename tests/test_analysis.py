"""Unit tests use mathematical test cases only; never research observations."""
import pandas as pd
import pytest
from autosafe.analysis import transfer_speed
from autosafe.llm import check_abstract_rule

def test_same_site_rejected():
    with pytest.raises(ValueError):
        transfer_speed(pd.DataFrame(),"A","A","car",3.0)

def test_rule_proxy():
    assert check_abstract_rule(marked_crosswalk=True,pedestrian_intends_or_is_crossing=True,crossing_enabled=False)=="proxy_violated"
    assert check_abstract_rule(marked_crosswalk=None,pedestrian_intends_or_is_crossing=True,crossing_enabled=False)=="unknown"
    assert check_abstract_rule(marked_crosswalk=False,pedestrian_intends_or_is_crossing=True,crossing_enabled=False)=="not_applicable"
