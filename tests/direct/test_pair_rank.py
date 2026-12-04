import json
import re

import pytest


CODES = ["AUS", "BRA", "CAN", "DEU"]
INDICATOR = "EG.ELC.RNEW.ZS"
BASE = "https://api.worldbank.org/v2/country/"


@pytest.fixture
def contract(direct_deploy):
    return direct_deploy("contracts/pair_rank.py", sdk_version="v0.2.16")


def provide(vm, year, values, *, transform=None, meta_changes=None, status=200):
    meta = {"page": 1, "pages": 1, "total": len(CODES), "sourceid": "2", **(meta_changes or {})}
    rows = [{"countryiso3code": code, "indicator": {"id": INDICATOR}, "date": str(year), "value": value}
            for code, value in zip(CODES, values)]
    if transform:
        rows = transform(rows)
    url = f"{BASE}{';'.join(CODES)}/indicator/{INDICATOR}?format=json&date={year}&per_page=12"
    vm.mock_web(re.escape(url), {"status": status, "body": json.dumps([meta, rows]).encode()})


def response(vm, next_values):
    vm.clear_mocks()
    provide(vm, 2000, [10, 20, 30, 40], transform=lambda rows: rows[::-1])
    provide(vm, 2020, next_values)


def test_ties_zero_and_exact_threshold(direct_vm, contract, direct_bob):
    response(direct_vm, [11, 19, 30, 42])
    with direct_vm.prank(direct_bob):
        record = contract.record(CODES[::-1], 2000, 2020)
    assert record["doubled_ranks"] == [3, 3, 0, 6]
    assert record["sign_patterns"] == 8
    assert record["observed_positive_rank2"] == 9
    assert record["histogram"][::3] == [1, 2, 2, 2, 1]
    assert record["tail_counts"] == {"two-sided": 6, "later-higher": 3, "later-lower": 7}
    assert contract.get_comparison(CODES, 2000, 2020) == record
    assert contract.evaluate_tail(CODES, 2000, 2020, "later-higher", 3, 8)["at_or_below"] is True
    assert contract.evaluate_tail(CODES, 2000, 2020, "later-higher", 374, 1000)["at_or_below"] is False
    assert contract.evaluate_tail(CODES, 2000, 2020, "later-higher", 1, 0) is None


def test_evidence_change_with_same_distribution_is_rejected(direct_vm, contract):
    response(direct_vm, [11, 19, 30, 42])
    profile = contract.record(CODES, 2000, 2020)
    assert direct_vm.run_validator() is True
    response(direct_vm, [11, 19, 30, 43])
    assert direct_vm.run_validator() is False
    assert contract.record(CODES, 2000, 2020) == profile


def test_every_zero_uses_one_sign_pattern_and_inclusive_tails(direct_vm, contract):
    response(direct_vm, [10, 20, 30, 40])
    profile = contract.record(CODES, 2000, 2020)
    assert profile["histogram"] == [1]
    assert profile["sign_patterns"] == 1
    assert profile["tail_counts"] == {"two-sided": 1, "later-higher": 1, "later-lower": 1}


def test_decimal_rounding_is_half_up(direct_vm, contract):
    response(direct_vm, [10.005, 20.004, 30.999, 40.999])
    profile = contract.record(CODES, 2000, 2020)
    assert profile["differences_bp"] == [1, 0, 100, 100]


@pytest.mark.parametrize("transform", [
    lambda rows: rows[1:],
    lambda rows: [rows[0], *rows[:-1]],
    lambda rows: [{**rows[0], "date": "2019"}, *rows[1:]],
    lambda rows: [{**rows[0], "value": None}, *rows[1:]],
    lambda rows: [{**rows[0], "value": 100.001}, *rows[1:]],
    lambda rows: [{**rows[0], "indicator": {"id": "OTHER"}}, *rows[1:]],
])
def test_bad_evidence_leaves_no_profile(direct_vm, contract, transform):
    provide(direct_vm, 2000, [10, 20, 30, 40], transform=transform)
    with direct_vm.expect_revert("Invalid or incomplete World Bank evidence"):
        contract.record(CODES, 2000, 2020)
    assert contract.get_comparison(CODES, 2000, 2020) is None


def test_duplicate_and_aggregate_codes_revert_before_fetch(direct_vm, contract):
    for cohort in [["AUS", "AUS"], ["AUS", "WLD"]]:
        with direct_vm.expect_revert("Invalid years or economy cohort"):
            contract.record(cohort, 2000, 2020)
