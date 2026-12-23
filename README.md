# carrier-safety-doctor

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://github.com/aamirtechs/carrier-safety-doctor/blob/main/LICENSE) [![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)](https://github.com/aamirtechs/carrier-safety-doctor/issues)

A zero-dependency Python CLI that audits a carrier
safety snapshot CSV export against the FMCSA
intervention thresholds and the broker vetting rules
that decide whether a carrier gets the load: any CSA
BASIC percentile at or above the threshold for the
carrier type, a Conditional or Unsatisfactory safety
rating, an out-of-service rate above the national
average, carriers with too few inspections to score,
duplicate MC numbers, and bad data such as malformed
rows, invalid percentiles, and bad dates. Every carrier
gets a pass or hold verdict, so a dispatcher can vet a
whole carrier list before tendering a single load.

Every broker and dispatcher vets a carrier before
tendering a load, because tendering to a flagged carrier
is the core of negligent-selection exposure. FMCSA flags
a general carrier for intervention at 65 percent in
Unsafe Driving, HOS Compliance, and Crash Indicator,
and at 80 percent in the other BASICs. Hazmat carriers
are flagged at 60 and 75, and passenger carriers at 50
and 65. FMCSA SAFER and vetting SaaS tools such as
Carrier411, Highway, and MyCarrierPackets check one
carrier at a time inside paid tools; no free offline CLI
audits a whole carrier list CSV against the threshold
table.

## Install

Requires Python 3.9 or newer. No dependencies beyond the
standard library.

```bash
pip install carrier-safety-doctor
```

Or run it straight from the source checkout:

```bash
python3 carrier_safety_doctor.py examples/carrier-safety.csv
```

## Input format

A CSV export with a header row, one row per carrier.
Columns used: `carrier` (or `carrier_name`, `name`,
`company`), `mc_number` (or `mc`, `mc_no`, `mc_num`),
`operation_type` (or `operation`, `carrier_type`,
`type`), the seven BASIC percentiles
(`unsafe_driving`, `hos_compliance`, `crash_indicator`,
`vehicle_maintenance`, `driver_fitness`,
`controlled_substances`, `hazmat_compliance`),
`safety_rating` (or `rating`), `inspections` (or
`inspection_count`, `total_inspections`), `oos_rate`
(or `out_of_service_rate`, `oos`), `crashes` (or
`reportable_crashes`, `crashes_24mo`,
`crashes_24_months`), and an optional `snapshot_date`
(or `date`, `as_of_date`). Extra columns are ignored,
so a full safety snapshot export works as-is. A UTF-8
BOM header is handled. Only `carrier` and `mc_number`
are required; the other columns are optional, and the
checks that need a missing column are skipped.

Operation type is `general`, `hazmat`, or `passenger`
(`general freight` and `passenger carrier` are accepted
too, as is `hm` for hazmat). An unknown operation type
is an error, and the general thresholds are used for
that carrier. Safety rating accepts Satisfactory,
Conditional, Unsatisfactory, None, Not Rated, and
Unrated, case-insensitive; a blank rating means the
carrier is unrated and no finding fires. Percentiles
are numbers from 0 to 100; a blank percentile means
the BASIC was not scored for that carrier, which is
normal when FMCSA has too little data. Snapshot dates
accept ISO dates (`2026-11-01`), day/month/year, and
month/day/year. MC numbers compare after stripping
whitespace, case, and a leading `MC` prefix, so
`MC123456`, `mc-123456`, and `123456` are the same
carrier.

```csv
carrier,mc_number,operation_type,unsafe_driving,hos_compliance,crash_indicator,vehicle_maintenance,driver_fitness,controlled_substances,hazmat_compliance,safety_rating,inspections,oos_rate,crashes,snapshot_date
Blue Ridge Freight,MC123456,general,72,40,30,55,20,10,,Satisfactory,42,12.5,1,2026-11-01
Gulf Coast Carriers,MC345678,hazmat,55,45,61,70,30,25,78,Satisfactory,55,24.0,2,2026-11-01
Sunshine State Tours,MC456789,passenger,52,48,30,66,40,12,,Satisfactory,28,9.0,0,2026-11-01
```

The intervention thresholds are the FMCSA ones: general
carriers 65 for Unsafe Driving, HOS Compliance, and
Crash Indicator, and 80 for the other BASICs; hazmat
carriers 60 and 75; passenger carriers 50 and 65. A
percentile exactly on its threshold is flagged. The
out-of-service limit defaults to 20 percent, about the
national vehicle out-of-service average, and is set
with `--oos-limit`. A carrier with fewer than 5
inspections is too thin to score reliably, set with
`--min-inspections`. A snapshot older than 90 days is
stale for vetting, set with `--stale-days`.

## What it checks

Errors, the ones that mean an intervention-level
problem or badly recorded numbers:

* `basic-threshold`: a BASIC percentile at or above the
  intervention threshold for the carrier type (65/80
  general, 60/75 hazmat, 50/65 passenger). One finding
  per BASIC over the line.
* `safety-rating`: a Conditional or Unsatisfactory
  safety rating.
* `duplicate-mc`: the same MC number twice, so the same
  carrier may be counted twice. The later row holds.
* `malformed-row`: a row with the wrong number of
  fields. The row is skipped and reported, never a
  crash.
* `empty-mc`: a row with no MC number, or an MC number
  with no digits. The row is skipped and reported.
* `invalid-percentile`: a BASIC percentile that is not
  a number from 0 to 100.
* `invalid-number`: inspections, out-of-service rate,
  or crashes that are not valid numbers (inspections
  and crashes must be whole numbers, the rate must be
  0 to 100).
* `invalid-operation-type`: an operation type that is
  not general, hazmat, or passenger. The general
  thresholds are used for that carrier.
* `invalid-rating`: a safety rating that is not
  Satisfactory, Conditional, Unsatisfactory, None, or
  Not Rated.
* `invalid-date`: a snapshot date that matches no known
  form (use `2026-11-01`).

Warnings, vetting signals worth investigating:

* `high-oos-rate`: the out-of-service rate is above
  `--oos-limit` (default 20 percent).
* `too-few-inspections`: fewer inspections than
  `--min-inspections` (default 5) are on record, so the
  carrier cannot be scored reliably.
* `future-snapshot`: the snapshot date is after
  `--as-of` (default now), so the snapshot is from the
  future.
* `stale-snapshot`: the snapshot date is more than
  `--stale-days` (default 90) old, past the vetting
  window.

The summary reports carriers audited, findings, errors,
and warnings, HOLD, CAUTION, and PASS counts, total
inspections, and total reportable crashes in 24 months,
with a per-carrier verdict table of carrier, MC number,
operation type, verdict, errors, and warnings. A
carrier with any error is HOLD, a carrier with warnings
only is CAUTION, and a clean carrier is PASS.

## Usage

```bash
python3 carrier_safety_doctor.py examples/carrier-safety.csv --as-of 2026-11-18
```

Captured output:

```
ERROR [invalid-percentile] MC556677: Unsafe Driving percentile '105' is not a number from 0 to 100
ERROR [invalid-percentile] MC667788: Unsafe Driving percentile 'abc' is not a number from 0 to 100
ERROR [invalid-rating] MC778899: safety rating 'Maybe' is not Satisfactory, Conditional, Unsatisfactory, None, or Not Rated
ERROR [invalid-number] MC889900: inspections '-2' is not a valid non-negative whole number
ERROR [invalid-number] MC990011: out-of-service rate '101' is not a number from 0 to 100
ERROR [invalid-number] MC101112: crashes '-1' is not a valid non-negative whole number
ERROR [invalid-operation-type] MC121314: operation type 'refrigerated' is not general, hazmat, or passenger, so the general thresholds are used
ERROR [duplicate-mc] MC123456: MC number MC123456 already appears for Blue Ridge Freight, so the same carrier may be counted twice
ERROR [malformed-row] row 25: row has 3 fields but the header has 15, so the row was skipped
ERROR [empty-mc] row 26: row has no MC number, so the row was skipped
ERROR [basic-threshold] MC123456: Unsafe Driving percentile 72 is at or above the 65 intervention threshold for general carriers (Blue Ridge Freight)
ERROR [basic-threshold] MC234567: HOS Compliance percentile 81 is at or above the 65 intervention threshold for general carriers (Lone Star Logistics)
ERROR [safety-rating] MC234567: safety rating is Conditional, so the carrier is held for vetting (Lone Star Logistics)
ERROR [basic-threshold] MC345678: Crash Indicator percentile 61 is at or above the 60 intervention threshold for hazmat carriers (Gulf Coast Carriers)
ERROR [basic-threshold] MC345678: Hazmat Compliance percentile 78 is at or above the 75 intervention threshold for hazmat carriers (Gulf Coast Carriers)
WARNING [high-oos-rate] MC345678: out-of-service rate 24% is above the 20% limit (Gulf Coast Carriers)
ERROR [basic-threshold] MC456789: Unsafe Driving percentile 52 is at or above the 50 intervention threshold for passenger carriers (Sunshine State Tours)
ERROR [basic-threshold] MC456789: Vehicle Maintenance percentile 66 is at or above the 65 intervention threshold for passenger carriers (Sunshine State Tours)
ERROR [safety-rating] MC567890: safety rating is Unsatisfactory, so the carrier is held for vetting (Mountain West Transport)
WARNING [high-oos-rate] MC567890: out-of-service rate 31.5% is above the 20% limit (Mountain West Transport)
ERROR [basic-threshold] MC789012: Unsafe Driving percentile 65 is at or above the 65 intervention threshold for general carriers (Desert Line Freight)
ERROR [basic-threshold] MC890123: Vehicle Maintenance percentile 80 is at or above the 80 intervention threshold for general carriers (River Valley Trucking)
WARNING [too-few-inspections] MC901234: only 3 inspections on record, below the 5 needed to score the carrier reliably (Bay Area Express)
WARNING [too-few-inspections] MC112233: only 0 inspections on record, below the 5 needed to score the carrier reliably (Cascade Freight Lines)
WARNING [high-oos-rate] MC223344: out-of-service rate 22% is above the 20% limit (Heartland Carriers)
ERROR [basic-threshold] MC334455: Unsafe Driving percentile 60 is at or above the 60 intervention threshold for hazmat carriers (Coastal Reefer Co)
ERROR [basic-threshold] MC445566: Unsafe Driving percentile 50 is at or above the 50 intervention threshold for passenger carriers (Empire State Movers)
ERROR [basic-threshold] MC445566: Vehicle Maintenance percentile 65 is at or above the 65 intervention threshold for passenger carriers (Empire State Movers)
WARNING [future-snapshot] MC131415: snapshot date 2027-01-15 is after the as-of date 2026-11-18, so the snapshot is from the future (Tar Heel Trucking)
WARNING [stale-snapshot] MC141516: snapshot date 2026-07-01 is 140 days old, past the 90-day vetting window (Peach State Logistics)

Carriers: 26, findings: 30, errors: 23, warnings: 7
HOLD: 17, CAUTION: 5, PASS: 4
Total inspections: 582, total reportable crashes (24 months): 7

Per-carrier verdicts:
carrier                      mc         type       verdict  errors warnings
Blue Ridge Freight           MC123456   general    HOLD          1        0
Lone Star Logistics          MC234567   general    HOLD          2        0
Gulf Coast Carriers          MC345678   hazmat     HOLD          2        1
Sunshine State Tours         MC456789   passenger  HOLD          2        0
Mountain West Transport      MC567890   general    HOLD          1        1
Prairie Hauling Co           MC678901   general    PASS          0        0
Desert Line Freight          MC789012   general    HOLD          1        0
River Valley Trucking        MC890123   general    HOLD          1        0
Bay Area Express             MC901234   general    CAUTION       0        1
Cascade Freight Lines        MC112233   general    CAUTION       0        1
Heartland Carriers           MC223344   general    CAUTION       0        1
Coastal Reefer Co            MC334455   hazmat     HOLD          1        0
Empire State Movers          MC445566   passenger  HOLD          2        0
Volunteer State Freight      MC556677   general    HOLD          1        0
Palmetto Transport           MC667788   general    HOLD          1        0
Buckeye Freight              MC778899   general    HOLD          1        0
Badger State Lines           MC889900   general    HOLD          1        0
Sooner Freight               MC990011   general    HOLD          1        0
Hawkeye Transport            MC101112   general    HOLD          1        0
Show-Me Carriers             MC121314   general    HOLD          1        0
Blue Ridge Freight           MC123456   general    HOLD          1        0
Tar Heel Trucking            MC131415   general    CAUTION       0        1
Peach State Logistics        MC141516   general    CAUTION       0        1
Silver State Freight         MC151617   general    PASS          0        0
Keystone Freight             MC161718   general    PASS          0        0
Magnolia Transport           MC181920   general    PASS          0        0
```

The sample has 28 rows; the malformed row 25 and the
row with no MC number are skipped, so 26 carriers are
audited. The headline numbers are 17 HOLD, 5 CAUTION,
and 4 PASS, with 582 total inspections and 7 reportable
crashes. The worst cases are Blue Ridge Freight, with
Unsafe Driving at 72 against the 65 general threshold,
Lone Star Logistics, with HOS Compliance at 81 plus a
Conditional rating, Gulf Coast Carriers, a hazmat
carrier with Crash Indicator at 61 against 60 and
Hazmat Compliance at 78 against 75, Mountain West
Transport, with an Unsatisfactory rating and a 31.5
percent out-of-service rate, and the duplicate MC123456
for Blue Ridge Freight. The boundary cases all behave:
Prairie Hauling Co sits at 64.9 and 79.9, just under
both general thresholds, with an out-of-service rate of
exactly 20.0, and passes clean; Desert Line Freight at
exactly 65, River Valley Trucking at exactly 80,
Coastal Reefer Co at exactly 60, and Empire State
Movers at exactly 50 and 65 are all flagged; Silver
State Freight with exactly 5 inspections is not flagged
as too thin; and Keystone Freight, with every BASIC
blank, and Magnolia Transport, rated Not Rated, both
pass.

Use it as a CI gate: `--check` exits 1 when any error is
found, and 0 otherwise. On the sample above it exits 1:

```bash
python3 carrier_safety_doctor.py examples/carrier-safety.csv --as-of 2026-11-18 --check
```

On `examples/clean.csv`, three clean carriers, it
exits 0:

```
Carriers: 3, findings: 0, errors: 0, warnings: 0
HOLD: 0, CAUTION: 0, PASS: 3
Total inspections: 103, total reportable crashes (24 months): 1

Per-carrier verdicts:
carrier                      mc         type       verdict  errors warnings
Blue Ridge Freight           MC123456   general    PASS          0        0
Sunshine State Tours         MC456789   passenger  PASS          0        0
Prairie Hauling Co           MC678901   general    PASS          0        0

All carriers clean.
```

With `--strict`, `--check` also fails on warnings.
`examples/warnings-only.csv` has one carrier with too
few inspections, one with a high out-of-service rate,
and one with a stale snapshot, so it passes `--check`
(exit 0) and fails `--check --strict` (exit 1). With a
higher out-of-service limit the two marginal warnings
drop out of the sample report:

```bash
python3 carrier_safety_doctor.py examples/carrier-safety.csv --as-of 2026-11-18 --oos-limit 25
```

That run still exits 0 without `--check`, but the
`high-oos-rate` warnings for Gulf Coast Carriers (24
percent) and Heartland Carriers (22 percent) are gone,
leaving 28 findings and 5 warnings, with Mountain West
Transport (31.5 percent) still flagged. With a lower
inspection floor the thin-carrier warning drops out
too:

```bash
python3 carrier_safety_doctor.py examples/carrier-safety.csv --as-of 2026-11-18 --min-inspections 1
```

That run leaves 29 findings and 6 warnings: Bay Area
Express (3 inspections) is no longer flagged, but
Cascade Freight Lines (0 inspections) still is. With a
longer vetting window the stale snapshot drops out:

```bash
python3 carrier_safety_doctor.py examples/carrier-safety.csv --as-of 2026-11-18 --stale-days 200
```

That run leaves 29 findings and 6 warnings: Peach
State Logistics (140 days old) is no longer flagged.

`--json` emits the summary, the per-carrier verdicts,
and the findings as JSON, and `--out` writes the report
to a file.

## Options

| Flag | Meaning |
| --- | --- |
| `--oos-limit` | An out-of-service rate above this percent is flagged (default: 20) |
| `--crashes-limit` | Flag reportable crashes in 24 months strictly above this non-negative whole-number limit (disabled by default) |
| `--min-inspections` | A carrier with fewer inspections than this is flagged as too thin to score (default: 5) |
| `--stale-days` | A snapshot older than this many days is flagged as stale (default: 90) |
| `--as-of` | Date to compare snapshot dates against, for example 2026-11-18 (default: now) |
| `--json` | Emit JSON instead of text |
| `--check` | Exit 1 if any error is found |
| `--strict` | With --check, also exit 1 on warnings |
| `--verdicts-out` | Write carrier, mc, operation_type, verdict, errors and warnings to a UTF-8 CSV file |
| `--out` | Write the report to a file |

## Edge cases

* A row with too many or too few fields is a malformed-row
  error and is skipped; the rest of the file is still
  audited.
* A row with no MC number is an empty-mc error and is
  skipped. A carrier name is not required; only the MC
  number identifies the carrier.
* A bad percentile, rating, or date is an error, and the
  row is still audited on the fields that did parse, so
  one bad value never hides the other problems on the
  row.
* A percentile exactly on its threshold is flagged, and
  a percentile a tenth below it passes, so the
  intervention line is exact.
* An out-of-service rate exactly on the limit passes,
  and a snapshot exactly `--stale-days` old passes, so
  normal rounding does not flag a carrier.
* A carrier with too few inspections still gets its
  BASIC thresholds checked; the thin-data warning adds
  context, it does not hide an over-threshold BASIC.
* An unknown operation type is an error, and the general
  thresholds are used for that carrier so the audit
  stays useful.
* A blank BASIC percentile means the BASIC was not
  scored and produces no finding. A blank safety rating
  means the carrier is unrated and produces no finding.
* A blank line in the file is skipped silently. A
  carrier that appears twice under the same MC number
  appears twice in the verdict table, with the later row
  holding on the duplicate.
* `--as-of` makes runs reproducible: without it, the
  snapshot date checks compare against the current time.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

118 tests, all passing: percentile, count, and date
parsing, MC number and operation type normalization,
the threshold table for all three carrier types and
all seven BASICs, boundary values at and below every
threshold, safety ratings, out-of-service limits,
inspection minimums, snapshot staleness and future
dates, duplicate MC numbers, malformed rows, empty MC
numbers, invalid percentiles, numbers, ratings, and
dates, header aliases and BOM handling, verdicts and
summary counts, text and JSON output, `--check` and
`--strict` exit codes, and the shipped example files.
The same 118 tests pass under pytest.

## License

MIT. See [LICENSE](LICENSE).

### Optional crash-count threshold

`--crashes-limit 2` adds a `high-crashes` error for a carrier with more than
two reportable crashes in 24 months. Equality passes; `0` flags any positive
count. This is an optional user-selected vetting limit, not an FMCSA threshold.
Omitting the option preserves the existing findings. Missing or invalid crash
counts do not produce a crash-count finding; invalid counts retain their
existing validation error.


### Export verdicts to a spreadsheet

Use `--verdicts-out verdicts.csv` to export the per-carrier verdict table.
The CSV contains `carrier,mc,operation_type,verdict,errors,warnings`, with
one row per audited carrier. The regular text/JSON report and `--check` exit
status still work as usual. Combine with `--out report.txt` to save both
reports; use different paths for the CSV and regular report. An unwritable
CSV destination returns exit code 2.


### Highest out-of-service rate

The text summary names the carrier with the highest recorded out-of-service
rate, including its MC number, rate and inspection count. Missing or invalid
rates are excluded; the line is omitted when no rate is recorded. Zero is a
recorded rate, missing inspection counts display as `n/a`, and tied rates
retain the first input row. JSON output is unchanged.


### Highest-error carriers

The text report follows the per-carrier verdicts with up to five carriers
with errors, ordered by descending error count and then carrier name (MC
number breaks a remaining tie). Warning-only and clean carriers are excluded.
The table is omitted when there are no errors. The JSON report retains its
existing fields and original verdict order.
