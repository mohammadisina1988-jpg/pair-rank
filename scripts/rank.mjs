import assert from "node:assert/strict";
import { createHash } from "node:crypto";

export const codes = "AUS BRA CAN CHN DEU ESP FRA GBR IND ITA JPN USA".split(" ");
export const earlier = 2000;
export const later = 2020;
export const args = [codes, BigInt(earlier), BigInt(later)];
export const indicator = "EG.ELC.RNEW.ZS";
export const sha = value => createHash("sha256").update(value).digest("hex");

export function canonical(value) {
  if (typeof value === "bigint") return Number(value);
  if (Array.isArray(value)) return value.map(canonical);
  if (value instanceof Map) return canonical(Object.fromEntries(value));
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(Object.keys(value).sort().map(key => [key, canonical(value[key])]));
  }
  return value;
}

export function compileShares(payload, year) {
  const [header, rows] = JSON.parse(payload, (key, value, context) =>
    key === "value" && typeof value === "number" ? context.source : value);
  assert.deepEqual([header.page, header.pages, header.total, header.sourceid, rows.length], [1, 1, codes.length, "2", codes.length]);
  const sorted = rows.toSorted((left, right) => left.countryiso3code.localeCompare(right.countryiso3code));
  return sorted.map((row, index) => {
    assert.equal(row.countryiso3code, codes[index]);
    assert.equal(row.indicator.id, indicator);
    assert.equal(row.date, String(year));
    assert.equal(typeof row.value, "string");
    assert.match(row.value, /^(?:0|[1-9]\d{0,2})(?:\.\d{1,18})?$/);
    const [whole, fraction = ""] = row.value.split(".");
    const divisor = 10n ** BigInt(fraction.length);
    const unscaled = BigInt(whole + fraction);
    assert(unscaled <= 100n * divisor);
    return Number((200n * unscaled + divisor) / (2n * divisor));
  });
}

async function acquire(year) {
  const url = `https://api.worldbank.org/v2/country/${codes.join(";")}/indicator/${indicator}?format=json&date=${year}&per_page=12`;
  const response = await fetch(url, { signal: AbortSignal.timeout(22_000) });
  assert(response.ok, `World Bank HTTP ${response.status}`);
  return compileShares(await response.text(), year);
}

export function enumerateRanks(before, after) {
  const differences_bp = after.map((value, index) => value - before[index]);
  const magnitudes = differences_bp.filter(Boolean).map(Math.abs);
  const doubled_ranks = differences_bp.map(value => {
    if (!value) return 0;
    const magnitude = Math.abs(value);
    return 2 * magnitudes.filter(other => other < magnitude).length
      + magnitudes.filter(other => other === magnitude).length + 1;
  });
  const observed_positive_rank2 = doubled_ranks.reduce((sum, rank, index) => sum + (differences_bp[index] > 0 ? rank : 0), 0);
  const active = doubled_ranks.filter(Boolean);
  const total = active.reduce((sum, rank) => sum + rank, 0);
  const sign_patterns = 2 ** active.length;
  const histogram = Array(total + 1).fill(0);
  const tail_counts = { "two-sided": 0, "later-higher": 0, "later-lower": 0 };
  // Exhaustively enumerate labelled sign patterns to verify the contract's subset-sum DP.
  for (let pattern = 0; pattern < sign_patterns; pattern++) {
    const weight = active.reduce((sum, rank, index) => sum + ((pattern & (1 << index)) ? rank : 0), 0);
    histogram[weight]++;
    if (Math.abs(weight * 2 - total) >= Math.abs(observed_positive_rank2 * 2 - total)) tail_counts["two-sided"]++;
    if (weight >= observed_positive_rank2) tail_counts["later-higher"]++;
    if (weight <= observed_positive_rank2) tail_counts["later-lower"]++;
  }
  return { differences_bp, doubled_ranks, observed_positive_rank2, sign_patterns, histogram, tail_counts };
}

export async function independentlyRank() {
  const [earlier_bp, later_bp] = await Promise.all([acquire(earlier), acquire(later)]);
  const comparison = canonical({ earlier, later, codes, indicator, earlier_bp, later_bp,
    ...enumerateRanks(earlier_bp, later_bp) });
  assert.equal(comparison.sign_patterns, 4096);
  assert.equal(comparison.tail_counts["two-sided"], 6);
  return comparison;
}
