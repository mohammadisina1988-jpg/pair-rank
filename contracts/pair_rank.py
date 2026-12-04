# { "Depends": "py-genlayer:1jb45aa8ynh2a9c9xn3b7qqh8sm5q93hwfp7jqmwsfhh8jpz09h6" }

import json
import re

from genlayer import *


SOURCE = "https://api.worldbank.org/v2/country/"
INDICATOR = "EG.ELC.RNEW.ZS"
ECONOMIES = frozenset("AUS AUT BEL BRA CAN CHE CHL CHN COL DEU DNK ESP FIN FRA GBR GRC IND IRL ITA JPN KOR MEX NLD NOR NZL POL PRT SWE TUR USA ZAF".split())
TAILS = ("two-sided", "later-higher", "later-lower")


def _basis_points(value) -> int:
    raw = str(value)
    if re.fullmatch(r"(?:0|[1-9][0-9]{0,2})(?:\.[0-9]{1,18})?", raw) is None:
        raise ValueError("Invalid renewable share")
    whole, _, fraction = raw.partition(".")
    if int(whole) > 100 or (whole == "100" and fraction.strip("0")):
        raise ValueError("Renewable share exceeds 100 percent")
    thousandths = int(whole) * 1_000 + int(fraction[:3].ljust(3, "0"))
    return (thousandths + 5) // 10


def _shares(codes: list[str], year: int) -> list[int]:
    url = f"{SOURCE}{';'.join(codes)}/indicator/{INDICATOR}?format=json&date={year}&per_page=12"
    response = gl.nondet.web.get(url)
    if response.status != 200 or len(response.body) > 32_768:
        raise gl.vm.UserError("World Bank source unavailable")
    try:
        meta, rows = json.loads(response.body, parse_float=str)
        if (meta["page"] != 1 or meta["pages"] != 1 or meta["total"] != len(codes)
                or meta["sourceid"] != "2" or len(rows) != len(codes)):
            raise ValueError("Unexpected result size or data source")
        values = {}
        for row in rows:
            code = row["countryiso3code"]
            if code not in codes or code in values or row["date"] != str(year) or row["indicator"]["id"] != INDICATOR:
                raise ValueError("Unmatched or duplicate observation")
            values[code] = _basis_points(row["value"])
        return [values[code] for code in codes]
    except (ValueError, KeyError, TypeError):
        raise gl.vm.UserError("Invalid or incomplete World Bank evidence") from None


def _analyse(before: list[int], after: list[int]) -> dict:
    differences = [new - old for old, new in zip(before, after)]
    ordered = sorted((abs(value), index) for index, value in enumerate(differences) if value)
    doubled_ranks = [0] * len(differences)
    start = 0
    while start < len(ordered):
        end = start + 1
        while end < len(ordered) and ordered[end][0] == ordered[start][0]:
            end += 1
        rank = start + 1 + end
        for _, index in ordered[start:end]:
            doubled_ranks[index] = rank
        start = end

    total = sum(doubled_ranks)
    observed = sum(rank for rank, difference in zip(doubled_ranks, differences) if difference > 0)
    histogram = [1] + [0] * total
    maximum = 0
    for rank in doubled_ranks:
        if not rank:
            continue
        for score in range(maximum, -1, -1):
            histogram[score + rank] += histogram[score]
        maximum += rank
    extreme = abs(2 * observed - total)
    tails = {
        "two-sided": sum(count for score, count in enumerate(histogram) if abs(2 * score - total) >= extreme),
        "later-higher": sum(histogram[observed:]),
        "later-lower": sum(histogram[:observed + 1]),
    }
    return {"earlier_bp": before, "later_bp": after, "differences_bp": differences,
            "doubled_ranks": doubled_ranks, "observed_positive_rank2": observed,
            "sign_patterns": 1 << len(ordered), "histogram": histogram, "tail_counts": tails}


def _key(codes: list[str], earlier: int, later: int) -> str | None:
    if (not 1990 <= earlier < later <= 2099 or not 2 <= len(codes) <= 12
            or len(set(codes)) != len(codes) or any(code not in ECONOMIES for code in codes)):
        return None
    return f"{earlier}/{later}/{'-'.join(sorted(codes))}"


class PairRank(gl.Contract):
    comparisons: TreeMap[str, str]

    def __init__(self):
        pass

    @gl.public.write
    def record(self, codes: list[str], earlier: u256, later: u256) -> dict:
        old, new = int(earlier), int(later)
        key = _key(codes, old, new)
        if key is None:
            raise gl.vm.UserError("Invalid years or economy cohort")
        countries = sorted(codes)
        if key in self.comparisons:
            return json.loads(self.comparisons[key])

        def evaluate() -> str:
            before = _shares(countries, old)
            after = _shares(countries, new)
            result = _analyse(before, after)
            result.update({"earlier": old, "later": new, "codes": countries, "indicator": INDICATOR})
            return json.dumps(result, sort_keys=True, separators=(",", ":"))

        def validate(leader) -> bool:
            if not isinstance(leader, gl.vm.Return):
                return False
            try:
                return leader.calldata == evaluate()
            except gl.vm.UserError:
                return False

        result = gl.vm.run_nondet_unsafe(evaluate, validate)
        self.comparisons[key] = result
        return json.loads(result)

    @gl.public.view
    def get_comparison(self, codes: list[str], earlier: u256, later: u256) -> dict | None:
        key = _key(codes, int(earlier), int(later))
        return json.loads(self.comparisons[key]) if key is not None and key in self.comparisons else None

    @gl.public.view
    def evaluate_tail(self, codes: list[str], earlier: u256, later: u256, tail: str,
                      numerator: u256, denominator: u256) -> dict | None:
        if tail not in TAILS or not 0 < numerator <= denominator <= 1_000_000_000:
            return None
        profile = self.get_comparison(codes, earlier, later)
        if profile is None:
            return None
        count, patterns = profile["tail_counts"][tail], profile["sign_patterns"]
        return {"tail": tail, "count": count, "patterns": patterns,
                "at_or_below": count * int(denominator) <= patterns * int(numerator)}
