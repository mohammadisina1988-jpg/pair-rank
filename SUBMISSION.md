# PairRank

**Category** · Intelligent Contracts

PairRank turns two independently sourced sets of World Bank renewable-electricity shares into a reusable paired signed-rank distribution. The contract pairs observations by country, handles tied and zero differences explicitly, and stores the full reference distribution. Another contract can read either directional tail or the two-sided tail at an exact rational cutoff.

The leader and each validator retrieve both years from the World Bank API and independently verify the country, year, indicator and completeness of every row. They derive ranks and tail counts from the normalized observations and agree on every histogram coefficient and evidence value. The proof tool independently enumerates sign patterns to verify the contract's subset-sum calculation.

In the finalized 12-country StudioNet comparison between 2000 and 2020, the two-sided tail is exactly 6 of 4,096 sign patterns. Contract reads show it meets `3/2048` at equality and exceeds `2/2048`. These fractions describe a conditional sign-flip reference for the selected cohort. [StudioNet contract](https://explorer-studio.genlayer.com/address/0x632B72626e043f2A13a071739476A383E858bB3D) · [Finalized comparison](https://explorer-studio.genlayer.com/tx/0x0b2fdf8a9125d696ce05b04b2c2a4b17e68089bb7c30e4ed07efda049722b663) · [Proof journal](proofs/studionet.json) · [Source and algorithm](README.md)
