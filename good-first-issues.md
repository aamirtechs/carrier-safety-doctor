# Good first issues

Seeded issues for new contributors. File each one on GitHub with
the `good first issue` and `help wanted` labels.

## 1. Add a worst carriers table

Title: Show the carriers with the most errors

Description: After the per-carrier verdict table, print a
short table of the five carriers with the most errors
(carrier, MC number, errors, warnings), so a dispatcher
can see at a glance which carriers to drop first. Only
carriers with at least one error appear. Ties should
break by carrier name.

Difficulty: Easy

Acceptance criteria: the table appears in text output with
the correct top five for the sample file (Empire State
Movers, Gulf Coast Carriers, Lone Star Logistics, and
Sunshine State Tours at 2 errors each, then Badger State
Lines at 1 error, first among the one-error carriers
alphabetically); JSON output is unchanged; a test
checks the table rows.

## 2. Report the highest out-of-service rate in the summary

Title: Print the carrier with the highest out-of-service rate

Description: Add one line to the text summary naming the
carrier with the highest out-of-service rate (carrier,
MC number, rate, inspections), so a dispatcher can act
on the worst case without reading every finding. When
no carrier has an out-of-service rate, the line is
omitted.

Difficulty: Easy

Acceptance criteria: the line appears for the sample file
naming Mountain West Transport, MC567890, 31.5 percent,
60 inspections; it is absent for a file with no
out-of-service rates; JSON output is unchanged; a test
checks both cases.

## 3. Let teams set a crash limit

Title: Flag carriers with too many reportable crashes

Description: The audit reports crash counts but has no
rule on them, even though a carrier with several
reportable crashes in 24 months is a vetting risk. Add
a --crashes-limit flag (whole number) so a carrier with
more crashes than the limit gets a high-crashes error.
When the flag is absent, no crash-count finding fires,
as today.

Difficulty: Easy

Acceptance criteria: with --crashes-limit 2 the sample
gains one error, Mountain West Transport with 3
crashes, so the sample goes from 30 findings and 23
errors to 31 findings and 24 errors; with
--crashes-limit 3 the sample is unchanged; a test
covers the limit; README documents the flag.

## 4. Export the per-carrier verdict table as CSV

Title: Write the per-carrier verdicts to a CSV file

Description: Add a --verdicts-out flag that writes the
per-carrier verdict table (carrier, mc, operation_type,
verdict, errors, warnings) to a CSV file, so the
verdicts can go straight into a spreadsheet or a
carrier vetting worksheet. The text report is unchanged.

Difficulty: Easy

Acceptance criteria: with --verdicts-out verdicts.csv the
file has the header above and 26 rows for the sample
file, and the first data row reads Blue Ridge Freight,
MC123456, general, HOLD, 1, 0; a test checks the file
contents.
