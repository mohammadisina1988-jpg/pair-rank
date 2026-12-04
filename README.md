# PairRank

**An exact, onchain signed-rank distribution for paired renewable-electricity shares.**

[![GenVM checks](https://github.com/mohammadisina1988-jpg/pair-rank/actions/workflows/checks.yml/badge.svg)](https://github.com/mohammadisina1988-jpg/pair-rank/actions/workflows/checks.yml)
[Contract](contracts/pair_rank.py) · [Direct tests](tests/direct) · [Submission](SUBMISSION.md)

[StudioNet contract](https://explorer-studio.genlayer.com/address/0x632B72626e043f2A13a071739476A383E858bB3D) · [Proof journal](proofs/studionet.json)

PairRank compares the same cohort in two years using World Bank renewable electricity shares. A single agreed comparison serves later queries for two-sided or directional tails at any supported rational cutoff. Consumers can audit every matched observation and count.

```mermaid
flowchart LR
    W[World Bank observations for both years] --> L[Leader fetches and pairs by economy]
    W --> V[Each validator refetches and pairs independently]
    L --> P[Build exact signed-rank histogram]
    V --> C{Exact evidence and result agreement}
    P --> C
    C --> S[Store immutable comparison]
    S --> Q[Query any supported rational cutoff]
```

## Evidence and consensus

The cohort contains 2–12 distinct supported country codes. Each GenVM node independently retrieves every requested country-year value from World Development Indicators source `2` and indicator `EG.ELC.RNEW.ZS`. Each node verifies country, year, indicator, response size, and uniqueness. It rounds reported percentages to a hundredth of a percentage point, with halfway cases rounded up. Missing values invalidate the comparison. Validators recompute the paired differences, all ranks, the entire histogram, and the inclusive tail counts, then require exact agreement. [World Bank indicator](https://data.worldbank.org/indicator/EG.ELC.RNEW.ZS) · [GenLayer equivalence](https://docs.genlayer.com/developers/intelligent-contracts/equivalence-principle)

The record captures the values observed at execution and makes no subsequent revisions. Country order is canonical. `record` returns an existing record for the same cohort and years.

## Exact distribution

The contract drops zero differences, ranks absolute differences, and gives ties the average of their occupied ranks. Doubling the ranks retains half ranks as integers. For doubled ranks `r`, the histogram coefficients are the product of factors `(1 + xʳ)`. The coefficient at index `s` counts equally weighted sign patterns whose positive ranks sum to `s`.

Both directional tails include the observed score. The two-sided tail counts scores at least as far from the center as the observed score. `evaluate_tail` compares the count fraction with the requested cutoff by cross-multiplication. Inputs are a tail name and positive `numerator ≤ denominator ≤ 1_000_000_000`.

These fractions are conditional on equally likely sign assignments. Country selection and cross-country dependence affect how a reader can interpret the result. The example demonstrates the exact calculation for a chosen cohort.

| Method | Result |
| --- | --- |
| `record(codes, earlier, later)` | Fetch the two complete sets of observations and store the exact comparison. |
| `get_comparison(codes, earlier, later)` | Read paired observations, doubled ranks, the histogram and tail counts. |
| `evaluate_tail(codes, earlier, later, tail, numerator, denominator)` | Read the tail count, denominator, and whether the fraction meets the cutoff. |

Supported country codes are listed in `ECONOMIES` in the source. The API requires increasing years from 1990 through 2099 and complete observations for both years.

## StudioNet demonstration

Twelve countries are paired between 2000 and 2020. One has a lower renewable share and eleven have higher shares. The exact two-sided tail contains six of 4,096 sign patterns. It meets `3/2048` at equality and exceeds `2/2048`.

| Finalized transaction | Agree votes |
| --- | --- |
| [Deploy](https://explorer-studio.genlayer.com/tx/0x28ed17ac8eedcfe2e7a90aff845dd677fb5c02f028a9cffc781ef5fceaf3a26e) | 4 of 5 |
| [Record paired ranks](https://explorer-studio.genlayer.com/tx/0x0b2fdf8a9125d696ce05b04b2c2a4b17e68089bb7c30e4ed07efda049722b663) | 3 of 5 |

## Reproduce

```sh
python -m pip install -r requirements-dev.txt
genvm-lint download --version v0.2.16
genvm-lint check contracts/pair_rank.py
python -m pytest tests/direct -q
npm ci
npm run preflight
```

Run `npm run verify` to verify both finalized receipts, rerun the calculation using World Bank observations, and check the two cutoff queries against the deployed contract.
