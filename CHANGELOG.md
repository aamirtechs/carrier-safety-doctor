# Changelog

## 1.0.0 - 2026-11-27

Initial release.

* Carrier safety snapshot audit over a carrier list CSV
  export: every CSA BASIC percentile checked against
  the FMCSA intervention threshold for the carrier type
  (65/80 general, 60/75 hazmat, 50/65 passenger), with
  Unsafe Driving, HOS Compliance, and Crash Indicator
  on the lower threshold and the other BASICs on the
  higher one.
* Broker vetting rules: Conditional or Unsatisfactory
  safety ratings held, out-of-service rates above the
  national average flagged, carriers with too few
  inspections to score flagged, and snapshot dates
  checked for future dates and staleness past the
  vetting window.
* Per-carrier verdicts: HOLD when a carrier has any
  error, CAUTION when it has warnings only, PASS when
  it is clean, with a verdict table of carrier, MC
  number, operation type, verdict, errors, and
  warnings, plus HOLD, CAUTION, and PASS counts.
* Data quality checks: duplicate MC numbers (compared
  after stripping case, whitespace, and the MC prefix),
  malformed rows, rows with no MC number, invalid or
  out-of-range percentiles, invalid inspection counts,
  out-of-service rates, and crash counts, unknown
  operation types (general thresholds used as a
  fallback), invalid safety ratings, and unreadable
  snapshot dates.
* Defensive parsing: percentiles are Decimal math, so
  a percentile exactly on a threshold is flagged and a
  tenth below passes; a bad row is reported as a
  finding and never crashes the run. UTF-8 BOM headers
  and extra columns handled.
* Findings carry a carrier (the MC number), a rule
  name, a severity (error or warning), and a message;
  errors and warnings are counted in the summary.
* Text and --json output, --out file output, --oos-limit,
  --min-inspections, --stale-days, and --as-of
  thresholds, and a --check CI gate that exits 1 on
  errors (and on warnings with --strict).
* Zero dependencies, Python 3.9 or newer.
