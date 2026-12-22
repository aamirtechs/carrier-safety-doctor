"""Tests for carrier-safety-doctor."""

import csv
import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, datetime, timezone
from decimal import Decimal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import carrier_safety_doctor as csd

EXAMPLES = os.path.join(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__))), "examples")

AS_OF = datetime(2026, 11, 18, tzinfo=timezone.utc)

HEADER = ("carrier,mc_number,operation_type,unsafe_driving,"
          "hos_compliance,crash_indicator,vehicle_maintenance,"
          "driver_fitness,controlled_substances,hazmat_compliance,"
          "safety_rating,inspections,oos_rate,crashes,snapshot_date\n")


def write_file(content, suffix=".csv"):
    """Write content to a temp file and return its path."""
    handle = tempfile.NamedTemporaryFile(
        "w", suffix=suffix, delete=False, encoding="utf-8")
    handle.write(content)
    handle.close()
    return handle.name


def row(carrier="Acme Freight", mc="MC123456", operation="general",
        unsafe="30", hos="30", crash="20", vehicle="40",
        fitness="10", controlled="5", hazmat="",
        rating="Satisfactory", inspections="20", oos="5.0",
        crashes="0", snapshot="2026-11-01"):
    """Build one CSV row with the standard columns."""
    return ",".join([carrier, mc, operation, unsafe, hos, crash,
                     vehicle, fitness, controlled, hazmat, rating,
                     inspections, oos, crashes, snapshot]) + "\n"


def parse(content, as_of=AS_OF, **kwargs):
    """Parse CSV content and return (rows, findings)."""
    return csd.parse_csv(write_file(content), as_of, **kwargs)


def audit(content, as_of=AS_OF, **kwargs):
    """Parse CSV content and audit it, returning (rows, findings)."""
    rows, findings = parse(content, as_of)
    findings.extend(csd.audit(rows, as_of, **kwargs))
    return rows, findings


def rules(findings):
    """Return the sorted rule names of a findings list."""
    return sorted(item.rule for item in findings)


def by_rule(findings, rule):
    """Return the findings with one rule name."""
    return [item for item in findings if item.rule == rule]


def run_main(content, argv_extra=None):
    """Run main() on CSV content and return (exit code, output)."""
    path = write_file(content)
    argv = [path]
    if argv_extra:
        argv.extend(argv_extra)
    out = io.StringIO()
    with redirect_stdout(out):
        code = csd.main(argv)
    return code, out.getvalue()


class TestNumberParsing(unittest.TestCase):
    """parse_number and parse_percentile."""

    def test_plain_number(self):
        value, valid, empty = csd.parse_number("42.5")
        self.assertEqual(value, Decimal("42.5"))
        self.assertTrue(valid)
        self.assertFalse(empty)

    def test_empty_is_empty_not_invalid(self):
        value, valid, empty = csd.parse_number("")
        self.assertIsNone(value)
        self.assertTrue(valid)
        self.assertTrue(empty)

    def test_whitespace_only_is_empty(self):
        _value, valid, empty = csd.parse_number("   ")
        self.assertTrue(valid)
        self.assertTrue(empty)

    def test_none_is_empty(self):
        _value, valid, empty = csd.parse_number(None)
        self.assertTrue(valid)
        self.assertTrue(empty)

    def test_commas_and_dollar_sign(self):
        value, valid, _empty = csd.parse_number("$1,234.50")
        self.assertEqual(value, Decimal("1234.50"))
        self.assertTrue(valid)

    def test_text_is_invalid(self):
        _value, valid, empty = csd.parse_number("abc")
        self.assertFalse(valid)
        self.assertFalse(empty)

    def test_negative_is_invalid(self):
        _value, valid, _empty = csd.parse_number("-5")
        self.assertFalse(valid)

    def test_zero_is_valid(self):
        value, valid, _empty = csd.parse_number("0")
        self.assertEqual(value, Decimal("0"))
        self.assertTrue(valid)

    def test_percentile_zero_and_hundred(self):
        for text in ("0", "100", "100.0"):
            value, valid, _empty = csd.parse_percentile(text)
            self.assertTrue(valid, text)
            self.assertIsNotNone(value)

    def test_percentile_over_hundred_invalid(self):
        _value, valid, _empty = csd.parse_percentile("100.1")
        self.assertFalse(valid)

    def test_percentile_negative_invalid(self):
        _value, valid, _empty = csd.parse_percentile("-1")
        self.assertFalse(valid)

    def test_percentile_text_invalid(self):
        _value, valid, _empty = csd.parse_percentile("high")
        self.assertFalse(valid)

    def test_percentile_empty_means_not_scored(self):
        value, valid, empty = csd.parse_percentile("")
        self.assertIsNone(value)
        self.assertTrue(valid)
        self.assertTrue(empty)


class TestCountAndDateParsing(unittest.TestCase):
    """parse_count and parse_date."""

    def test_count_integer(self):
        value, valid, _empty = csd.parse_count("42")
        self.assertEqual(value, 42)
        self.assertTrue(valid)

    def test_count_zero(self):
        value, valid, _empty = csd.parse_count("0")
        self.assertEqual(value, 0)
        self.assertTrue(valid)

    def test_count_decimal_invalid(self):
        _value, valid, _empty = csd.parse_count("3.5")
        self.assertFalse(valid)

    def test_count_negative_invalid(self):
        _value, valid, _empty = csd.parse_count("-1")
        self.assertFalse(valid)

    def test_count_text_invalid(self):
        _value, valid, _empty = csd.parse_count("many")
        self.assertFalse(valid)

    def test_count_empty(self):
        value, valid, empty = csd.parse_count("")
        self.assertIsNone(value)
        self.assertTrue(valid)
        self.assertTrue(empty)

    def test_date_iso(self):
        self.assertEqual(csd.parse_date("2026-11-01"),
                         date(2026, 11, 1))

    def test_date_day_first(self):
        self.assertEqual(csd.parse_date("01/11/2026"),
                         date(2026, 11, 1))

    def test_date_month_first(self):
        self.assertEqual(csd.parse_date("11/01/2026"),
                         date(2026, 1, 11))

    def test_date_text_invalid(self):
        self.assertIsNone(csd.parse_date("yesterday"))

    def test_date_empty(self):
        self.assertIsNone(csd.parse_date(""))
        self.assertIsNone(csd.parse_date(None))

    def test_date_impossible(self):
        self.assertIsNone(csd.parse_date("2026-02-30"))


class TestNormalization(unittest.TestCase):
    """MC number and operation type normalization."""

    def test_mc_plain(self):
        self.assertEqual(csd.normalize_mc("123456"), "123456")

    def test_mc_prefix_and_case(self):
        self.assertEqual(csd.normalize_mc("mc-123456"), "123456")
        self.assertEqual(csd.normalize_mc("MC 123456"), "123456")

    def test_mc_spaces(self):
        self.assertEqual(csd.normalize_mc("  MC123456  "), "123456")

    def test_operation_aliases(self):
        self.assertEqual(csd.normalize_operation("general"), "general")
        self.assertEqual(csd.normalize_operation("General Freight"),
                         "general")
        self.assertEqual(csd.normalize_operation("HAZMAT"), "hazmat")
        self.assertEqual(csd.normalize_operation("hm"), "hazmat")
        self.assertEqual(csd.normalize_operation("Passenger Carrier"),
                         "passenger")

    def test_operation_unknown(self):
        self.assertIsNone(csd.normalize_operation("refrigerated"))
        self.assertIsNone(csd.normalize_operation(""))
        self.assertIsNone(csd.normalize_operation(None))

    def test_thresholds(self):
        self.assertEqual(csd.threshold_for("general", "unsafe_driving"),
                         Decimal("65"))
        self.assertEqual(csd.threshold_for("general",
                                           "vehicle_maintenance"),
                         Decimal("80"))
        self.assertEqual(csd.threshold_for("hazmat", "unsafe_driving"),
                         Decimal("60"))
        self.assertEqual(csd.threshold_for("hazmat",
                                           "vehicle_maintenance"),
                         Decimal("75"))
        self.assertEqual(csd.threshold_for("passenger",
                                           "crash_indicator"),
                         Decimal("50"))
        self.assertEqual(csd.threshold_for("passenger",
                                           "driver_fitness"),
                         Decimal("65"))


class TestBasicThresholds(unittest.TestCase):
    """BASIC percentile intervention thresholds."""

    def test_general_high_priority_at_threshold(self):
        _rows, findings = audit(HEADER + row(unsafe="65"))
        self.assertEqual(len(by_rule(findings, "basic-threshold")), 1)

    def test_general_high_priority_below_threshold(self):
        _rows, findings = audit(HEADER + row(unsafe="64.9"))
        self.assertEqual(by_rule(findings, "basic-threshold"), [])

    def test_general_other_at_threshold(self):
        _rows, findings = audit(HEADER + row(vehicle="80"))
        self.assertEqual(len(by_rule(findings, "basic-threshold")), 1)

    def test_general_other_below_threshold(self):
        _rows, findings = audit(HEADER + row(vehicle="79.9"))
        self.assertEqual(by_rule(findings, "basic-threshold"), [])

    def test_hazmat_thresholds(self):
        _rows, findings = audit(HEADER + row(operation="hazmat",
                                             unsafe="60", vehicle="75"))
        self.assertEqual(len(by_rule(findings, "basic-threshold")), 2)
        _rows, findings = audit(HEADER + row(operation="hazmat",
                                             unsafe="59.9",
                                             vehicle="74.9"))
        self.assertEqual(by_rule(findings, "basic-threshold"), [])

    def test_passenger_thresholds(self):
        _rows, findings = audit(HEADER + row(operation="passenger",
                                             unsafe="50", vehicle="65"))
        self.assertEqual(len(by_rule(findings, "basic-threshold")), 2)
        _rows, findings = audit(HEADER + row(operation="passenger",
                                             unsafe="49.9",
                                             vehicle="64.9"))
        self.assertEqual(by_rule(findings, "basic-threshold"), [])

    def test_all_three_high_priority_basics(self):
        _rows, findings = audit(HEADER + row(unsafe="90", hos="90",
                                             crash="90"))
        self.assertEqual(len(by_rule(findings, "basic-threshold")), 3)

    def test_blank_basic_is_not_scored(self):
        _rows, findings = audit(HEADER + row(unsafe="", hos="",
                                             crash="", vehicle="",
                                             fitness="", controlled="",
                                             hazmat=""))
        self.assertEqual(by_rule(findings, "basic-threshold"), [])

    def test_each_basic_can_trigger(self):
        for kwargs in ({"unsafe": "99"}, {"hos": "99"},
                       {"crash": "99"}, {"vehicle": "99"},
                       {"fitness": "99"}, {"controlled": "99"},
                       {"hazmat": "99"}):
            _rows, findings = audit(HEADER + row(**kwargs))
            self.assertEqual(len(by_rule(findings, "basic-threshold")),
                             1, kwargs)

    def test_finding_message_names_basic_and_threshold(self):
        _rows, findings = audit(HEADER + row(unsafe="72"))
        item = by_rule(findings, "basic-threshold")[0]
        self.assertIn("Unsafe Driving", item.message)
        self.assertIn("72", item.message)
        self.assertIn("65", item.message)
        self.assertEqual(item.severity, "error")
        self.assertEqual(item.carrier, "MC123456")


class TestSafetyRating(unittest.TestCase):
    """Safety rating rules."""

    def test_conditional_is_error(self):
        _rows, findings = audit(HEADER + row(rating="Conditional"))
        self.assertEqual(len(by_rule(findings, "safety-rating")), 1)

    def test_unsatisfactory_is_error(self):
        _rows, findings = audit(HEADER + row(rating="Unsatisfactory"))
        self.assertEqual(len(by_rule(findings, "safety-rating")), 1)

    def test_satisfactory_passes(self):
        _rows, findings = audit(HEADER + row(rating="Satisfactory"))
        self.assertEqual(by_rule(findings, "safety-rating"), [])

    def test_none_and_not_rated_pass(self):
        for rating in ("None", "Not Rated", "unrated", ""):
            _rows, findings = audit(HEADER + row(rating=rating))
            self.assertEqual(by_rule(findings, "safety-rating"), [],
                             rating)

    def test_rating_case_insensitive(self):
        _rows, findings = audit(HEADER + row(rating="CONDITIONAL"))
        self.assertEqual(len(by_rule(findings, "safety-rating")), 1)

    def test_invalid_rating_is_error(self):
        _rows, findings = audit(HEADER + row(rating="Maybe"))
        self.assertEqual(len(by_rule(findings, "invalid-rating")), 1)
        self.assertEqual(by_rule(findings, "safety-rating"), [])


class TestOosAndInspections(unittest.TestCase):
    """Out-of-service rate and inspection count rules."""

    def test_oos_above_limit_is_warning(self):
        _rows, findings = audit(HEADER + row(oos="20.1"))
        items = by_rule(findings, "high-oos-rate")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].severity, "warning")

    def test_oos_exactly_at_limit_passes(self):
        _rows, findings = audit(HEADER + row(oos="20"))
        self.assertEqual(by_rule(findings, "high-oos-rate"), [])

    def test_oos_below_limit_passes(self):
        _rows, findings = audit(HEADER + row(oos="19.9"))
        self.assertEqual(by_rule(findings, "high-oos-rate"), [])

    def test_oos_custom_limit(self):
        _rows, findings = audit(HEADER + row(oos="24"),
                                oos_limit=Decimal("25"))
        self.assertEqual(by_rule(findings, "high-oos-rate"), [])
        _rows, findings = audit(HEADER + row(oos="26"),
                                oos_limit=Decimal("25"))
        self.assertEqual(len(by_rule(findings, "high-oos-rate")), 1)

    def test_oos_blank_passes(self):
        _rows, findings = audit(HEADER + row(oos=""))
        self.assertEqual(by_rule(findings, "high-oos-rate"), [])

    def test_too_few_inspections_warning(self):
        _rows, findings = audit(HEADER + row(inspections="4"))
        items = by_rule(findings, "too-few-inspections")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].severity, "warning")

    def test_zero_inspections_warning(self):
        _rows, findings = audit(HEADER + row(inspections="0"))
        self.assertEqual(len(by_rule(findings, "too-few-inspections")),
                         1)

    def test_five_inspections_passes(self):
        _rows, findings = audit(HEADER + row(inspections="5"))
        self.assertEqual(by_rule(findings, "too-few-inspections"), [])

    def test_min_inspections_flag(self):
        _rows, findings = audit(HEADER + row(inspections="3"),
                                min_inspections=1)
        self.assertEqual(by_rule(findings, "too-few-inspections"), [])
        _rows, findings = audit(HEADER + row(inspections="3"),
                                min_inspections=10)
        self.assertEqual(len(by_rule(findings, "too-few-inspections")),
                         1)


class TestSnapshots(unittest.TestCase):
    """Snapshot date rules."""

    def test_future_snapshot_warning(self):
        _rows, findings = audit(HEADER + row(snapshot="2027-01-15"))
        items = by_rule(findings, "future-snapshot")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].severity, "warning")

    def test_stale_snapshot_warning(self):
        _rows, findings = audit(HEADER + row(snapshot="2026-07-01"))
        items = by_rule(findings, "stale-snapshot")
        self.assertEqual(len(items), 1)
        self.assertIn("140 days", items[0].message)

    def test_snapshot_exactly_stale_days_passes(self):
        _rows, findings = audit(HEADER + row(snapshot="2026-08-20"))
        self.assertEqual(by_rule(findings, "stale-snapshot"), [])

    def test_snapshot_one_day_over_stale(self):
        _rows, findings = audit(HEADER + row(snapshot="2026-08-19"))
        self.assertEqual(len(by_rule(findings, "stale-snapshot")), 1)

    def test_stale_days_flag(self):
        _rows, findings = audit(HEADER + row(snapshot="2026-07-01"),
                                stale_days=200)
        self.assertEqual(by_rule(findings, "stale-snapshot"), [])

    def test_snapshot_on_as_of_date_passes(self):
        _rows, findings = audit(HEADER + row(snapshot="2026-11-18"))
        self.assertEqual(by_rule(findings, "future-snapshot"), [])
        self.assertEqual(by_rule(findings, "stale-snapshot"), [])

    def test_invalid_snapshot_date_error(self):
        _rows, findings = audit(HEADER + row(snapshot="next week"))
        self.assertEqual(len(by_rule(findings, "invalid-date")), 1)

    def test_snapshot_blank_passes(self):
        _rows, findings = audit(HEADER + row(snapshot=""))
        self.assertEqual(by_rule(findings, "future-snapshot"), [])
        self.assertEqual(by_rule(findings, "stale-snapshot"), [])


class TestBadData(unittest.TestCase):
    """Malformed rows, duplicates, and invalid values."""

    def test_malformed_row_skipped(self):
        rows, findings = parse(HEADER + row() + "BADROW,1,2\n")
        self.assertEqual(len(rows), 1)
        self.assertEqual(len(by_rule(findings, "malformed-row")), 1)
        self.assertEqual(by_rule(findings, "malformed-row")[0].severity,
                         "error")

    def test_empty_mc_skipped(self):
        rows, findings = parse(HEADER + row(carrier="No MC", mc=""))
        self.assertEqual(len(rows), 0)
        self.assertEqual(len(by_rule(findings, "empty-mc")), 1)

    def test_mc_with_no_digits_skipped(self):
        rows, findings = parse(HEADER + row(mc="MC"))
        self.assertEqual(len(rows), 0)
        self.assertEqual(len(by_rule(findings, "empty-mc")), 1)

    def test_blank_lines_skipped_silently(self):
        rows, findings = parse(HEADER + "\n" + row() + "\n")
        self.assertEqual(len(rows), 1)
        self.assertEqual(findings, [])

    def test_duplicate_mc_exact(self):
        _rows, findings = audit(HEADER + row() + row())
        self.assertEqual(len(by_rule(findings, "duplicate-mc")), 1)

    def test_duplicate_mc_normalized(self):
        _rows, findings = audit(HEADER + row(mc="MC123456")
                                + row(carrier="Other Name",
                                      mc="123456"))
        self.assertEqual(len(by_rule(findings, "duplicate-mc")), 1)

    def test_duplicate_mc_case_and_dash(self):
        _rows, findings = audit(HEADER + row(mc="MC123456")
                                + row(mc="mc-123456"))
        self.assertEqual(len(by_rule(findings, "duplicate-mc")), 1)

    def test_different_mc_not_duplicate(self):
        _rows, findings = audit(HEADER + row(mc="MC123456")
                                + row(mc="MC654321"))
        self.assertEqual(by_rule(findings, "duplicate-mc"), [])

    def test_invalid_percentile_over_hundred(self):
        _rows, findings = audit(HEADER + row(unsafe="105"))
        self.assertEqual(len(by_rule(findings, "invalid-percentile")),
                         1)
        self.assertEqual(by_rule(findings, "basic-threshold"), [])

    def test_invalid_percentile_text(self):
        _rows, findings = audit(HEADER + row(hos="abc"))
        self.assertEqual(len(by_rule(findings, "invalid-percentile")),
                         1)

    def test_invalid_inspections_negative(self):
        _rows, findings = audit(HEADER + row(inspections="-2"))
        self.assertEqual(len(by_rule(findings, "invalid-number")), 1)

    def test_invalid_inspections_decimal(self):
        _rows, findings = audit(HEADER + row(inspections="3.5"))
        self.assertEqual(len(by_rule(findings, "invalid-number")), 1)

    def test_invalid_oos_over_hundred(self):
        _rows, findings = audit(HEADER + row(oos="101"))
        self.assertEqual(len(by_rule(findings, "invalid-number")), 1)

    def test_invalid_crashes_negative(self):
        _rows, findings = audit(HEADER + row(crashes="-1"))
        self.assertEqual(len(by_rule(findings, "invalid-number")), 1)

    def test_invalid_operation_type_uses_general(self):
        rows, findings = audit(HEADER + row(operation="refrigerated",
                                            unsafe="70"))
        self.assertEqual(len(by_rule(findings,
                                     "invalid-operation-type")), 1)
        self.assertEqual(len(by_rule(findings, "basic-threshold")), 1)
        self.assertEqual(rows[0]["operation"], "general")

    def test_invalid_operation_type_below_general_passes(self):
        _rows, findings = audit(HEADER + row(operation="refrigerated",
                                             unsafe="55"))
        self.assertEqual(len(by_rule(findings,
                                     "invalid-operation-type")), 1)
        self.assertEqual(by_rule(findings, "basic-threshold"), [])

    def test_missing_operation_defaults_general(self):
        rows, findings = audit(HEADER + row(operation=""))
        self.assertEqual(rows[0]["operation"], "general")
        self.assertEqual(by_rule(findings, "invalid-operation-type"),
                         [])

    def test_empty_file_errors(self):
        with self.assertRaises(ValueError):
            csd.parse_csv(write_file(""), AS_OF)

    def test_missing_carrier_column_errors(self):
        content = "mc_number,operation_type\nMC123456,general\n"
        with self.assertRaises(ValueError):
            csd.parse_csv(write_file(content), AS_OF)

    def test_missing_mc_column_errors(self):
        content = "carrier,operation_type\nAcme,general\n"
        with self.assertRaises(ValueError):
            csd.parse_csv(write_file(content), AS_OF)

    def test_missing_file_errors(self):
        with self.assertRaises(ValueError):
            csd.parse_csv("/tmp/does-not-exist-carrier.csv", AS_OF)

    def test_bom_header_handled(self):
        content = "\ufeff" + HEADER + row()
        rows, findings = parse(content)
        self.assertEqual(len(rows), 1)
        self.assertEqual(findings, [])

    def test_extra_columns_ignored(self):
        header = HEADER.rstrip("\n") + ",notes\n"
        content = header + row().rstrip("\n") + ",hello\n"
        rows, findings = parse(content)
        self.assertEqual(len(rows), 1)
        self.assertEqual(findings, [])

    def test_header_aliases(self):
        header = ("name,mc,carrier_type,unsafe,hos,crash,vehicle,"
                  "fitness,controlled,hazmat,rating,"
                  "inspection_count,out_of_service_rate,"
                  "reportable_crashes,snapshot_date\n")
        content = (header
                   + "Acme,MC999999,general,90,30,20,40,10,5,,"
                     "Satisfactory,20,5.0,0,2026-11-01\n")
        rows, findings = parse(content)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["mc"], "MC999999")
        self.assertEqual(rows[0]["operation"], "general")
        _rows2, findings2 = audit(content)
        self.assertEqual(len(by_rule(findings2, "basic-threshold")), 1)


class TestVerdictsAndSummary(unittest.TestCase):
    """Per-carrier verdicts and summary counts."""

    def verdicts_for(self, content, **kwargs):
        rows, findings = audit(content, **kwargs)
        return csd.verdicts(rows, findings), findings

    def test_clean_carrier_passes(self):
        entries, _findings = self.verdicts_for(HEADER + row())
        self.assertEqual(entries[0]["verdict"], "PASS")
        self.assertEqual(entries[0]["errors"], 0)
        self.assertEqual(entries[0]["warnings"], 0)

    def test_error_carrier_holds(self):
        entries, _findings = self.verdicts_for(HEADER + row(unsafe="90"))
        self.assertEqual(entries[0]["verdict"], "HOLD")
        self.assertEqual(entries[0]["errors"], 1)

    def test_warning_only_carrier_is_caution(self):
        entries, _findings = self.verdicts_for(
            HEADER + row(inspections="2"))
        self.assertEqual(entries[0]["verdict"], "CAUTION")
        self.assertEqual(entries[0]["warnings"], 1)

    def test_duplicate_mc_holds_later_row(self):
        entries, _findings = self.verdicts_for(
            HEADER + row() + row())
        self.assertEqual([item["verdict"] for item in entries],
                         ["PASS", "HOLD"])

    def test_malformed_row_does_not_change_verdicts(self):
        entries, _findings = self.verdicts_for(
            HEADER + row() + "BADROW,1,2\n")
        self.assertEqual(entries[0]["verdict"], "PASS")

    def test_summary_counts(self):
        rows, findings = audit(HEADER + row(unsafe="90")
                               + row(carrier="B Co", mc="MC222222",
                                     inspections="1")
                               + row(carrier="C Co", mc="MC333333"))
        entries = csd.verdicts(rows, findings)
        summary = csd.summarize(rows, findings, entries)
        self.assertEqual(summary["carriers"], 3)
        self.assertEqual(summary["errors"], 1)
        self.assertEqual(summary["warnings"], 1)
        self.assertEqual(summary["hold"], 1)
        self.assertEqual(summary["caution"], 1)
        self.assertEqual(summary["pass"], 1)
        self.assertEqual(summary["total_inspections"], 41)
        self.assertEqual(summary["total_crashes"], 0)

    def test_summary_totals_skip_invalid_counts(self):
        rows, findings = audit(HEADER + row(crashes="2")
                               + row(carrier="B Co", mc="MC222222",
                                     crashes="abc"))
        entries = csd.verdicts(rows, findings)
        summary = csd.summarize(rows, findings, entries)
        self.assertEqual(summary["total_crashes"], 2)

    def test_text_report_shows_verdict_table(self):
        rows, findings = audit(HEADER + row(unsafe="90"))
        entries = csd.verdicts(rows, findings)
        summary = csd.summarize(rows, findings, entries)
        text = csd.render_text(rows, findings, summary)
        self.assertIn("HOLD", text)
        self.assertIn("MC123456", text)
        self.assertIn("HOLD: 1, CAUTION: 0, PASS: 0", text)
        self.assertIn("Total inspections: 20", text)

    def test_text_report_clean_message(self):
        rows, findings = audit(HEADER + row())
        entries = csd.verdicts(rows, findings)
        summary = csd.summarize(rows, findings, entries)
        text = csd.render_text(rows, findings, summary)
        self.assertIn("All carriers clean.", text)

    def test_json_report_structure(self):
        rows, findings = audit(HEADER + row(unsafe="90"))
        entries = csd.verdicts(rows, findings)
        summary = csd.summarize(rows, findings, entries)
        report = json.loads(csd.render_json(rows, findings, summary))
        self.assertEqual(report["carriers"], 1)
        self.assertEqual(report["errors"], 1)
        self.assertEqual(report["hold"], 1)
        self.assertEqual(len(report["findings"]), 1)
        self.assertEqual(report["findings"][0]["rule"],
                         "basic-threshold")
        self.assertEqual(report["verdicts"][0]["verdict"], "HOLD")


class TestCli(unittest.TestCase):
    """CLI exit codes and flags."""

    def test_check_exits_one_on_error(self):
        code, _out = run_main(HEADER + row(unsafe="90"),
                              ["--check", "--as-of", "2026-11-18"])
        self.assertEqual(code, 1)

    def test_check_exits_zero_when_clean(self):
        code, _out = run_main(HEADER + row(),
                              ["--check", "--as-of", "2026-11-18"])
        self.assertEqual(code, 0)

    def test_check_passes_on_warnings_only(self):
        code, _out = run_main(HEADER + row(inspections="2"),
                              ["--check", "--as-of", "2026-11-18"])
        self.assertEqual(code, 0)

    def test_strict_fails_on_warnings(self):
        code, _out = run_main(HEADER + row(inspections="2"),
                              ["--check", "--strict",
                               "--as-of", "2026-11-18"])
        self.assertEqual(code, 1)

    def test_strict_passes_when_clean(self):
        code, _out = run_main(HEADER + row(),
                              ["--check", "--strict",
                               "--as-of", "2026-11-18"])
        self.assertEqual(code, 0)

    def test_json_flag(self):
        code, out = run_main(HEADER + row(),
                             ["--json", "--as-of", "2026-11-18"])
        self.assertEqual(code, 0)
        report = json.loads(out)
        self.assertEqual(report["carriers"], 1)
        self.assertEqual(report["findings"], [])

    def test_out_writes_file(self):
        path = write_file(HEADER + row())
        out_path = tempfile.mktemp(suffix=".txt")
        code = csd.main([path, "--out", out_path,
                         "--as-of", "2026-11-18"])
        self.assertEqual(code, 0)
        with open(out_path, encoding="utf-8") as handle:
            self.assertIn("All carriers clean.", handle.read())

    def test_out_bad_path_exits_two(self):
        path = write_file(HEADER + row())
        code = csd.main([path, "--out", "/tmp/no-such-dir/out.txt"])
        self.assertEqual(code, 2)

    def test_bad_as_of_exits_two(self):
        path = write_file(HEADER + row())
        code = csd.main([path, "--as-of", "not a date"])
        self.assertEqual(code, 2)

    def test_oos_limit_over_hundred_exits_two(self):
        path = write_file(HEADER + row())
        with self.assertRaises(SystemExit) as caught:
            csd.main([path, "--oos-limit", "101"])
        self.assertEqual(caught.exception.code, 2)

    def test_oos_limit_text_exits_two(self):
        path = write_file(HEADER + row())
        with self.assertRaises(SystemExit) as caught:
            csd.main([path, "--oos-limit", "high"])
        self.assertEqual(caught.exception.code, 2)

    def test_min_inspections_negative_exits_two(self):
        path = write_file(HEADER + row())
        with self.assertRaises(SystemExit) as caught:
            csd.main([path, "--min-inspections", "-1"])
        self.assertEqual(caught.exception.code, 2)

    def test_missing_file_exits_two(self):
        code = csd.main(["/tmp/does-not-exist-carrier.csv"])
        self.assertEqual(code, 2)

    def test_as_of_date_formats(self):
        code, _out = run_main(HEADER + row(snapshot="2026-11-01"),
                              ["--as-of", "18/11/2026", "--check"])
        self.assertEqual(code, 0)


class TestCrashLimit(unittest.TestCase):
    def test_limit_is_disabled_by_default(self):
        _rows, findings = audit(HEADER + row(crashes="50"))
        self.assertEqual(by_rule(findings, "high-crashes"), [])

    def test_limit_is_strictly_exceeded(self):
        for crashes, expected in (("1", 0), ("2", 0), ("3", 1)):
            with self.subTest(crashes=crashes):
                rows, findings = audit(HEADER + row(crashes=crashes),
                                       crashes_limit=2)
                hits = by_rule(findings, "high-crashes")
                self.assertEqual(len(hits), expected)
                if hits:
                    self.assertEqual(hits[0].severity, "error")
                    self.assertEqual(hits[0].carrier, "MC123456")
                    self.assertEqual(csd.verdicts(rows, findings)[0]["verdict"],
                                     "HOLD")

    def test_zero_limit_allows_zero_but_flags_one(self):
        for crashes, expected in (("0", 0), ("1", 1)):
            with self.subTest(crashes=crashes):
                _rows, findings = audit(HEADER + row(crashes=crashes),
                                        crashes_limit=0)
                self.assertEqual(len(by_rule(findings, "high-crashes")),
                                 expected)

    def test_missing_or_invalid_count_is_not_a_high_crash_finding(self):
        for crashes in ("", "abc", "-1", "1.5"):
            with self.subTest(crashes=crashes):
                _rows, findings = audit(HEADER + row(crashes=crashes),
                                        crashes_limit=0)
                self.assertEqual(by_rule(findings, "high-crashes"), [])

    def test_cli_reports_high_crashes_and_fails_check(self):
        code, output = run_main(HEADER + row(crashes="3"),
                               ["--crashes-limit", "2", "--check", "--json",
                                "--as-of", "2026-11-18"])
        self.assertEqual(code, 1)
        report = json.loads(output)
        self.assertEqual(report["findings"][0]["rule"], "high-crashes")
        self.assertEqual(report["verdicts"][0]["verdict"], "HOLD")

    def test_invalid_limit_is_a_usage_error(self):
        for limit in ("-1", "1.5", "many"):
            with self.subTest(limit=limit), self.assertRaises(SystemExit) as caught:
                csd.build_parser().parse_args(["snapshot.csv", "--crashes-limit", limit])
            self.assertEqual(caught.exception.code, 2)

    def test_sample_thresholds(self):
        path = os.path.join(EXAMPLES, "carrier-safety.csv")
        for limit, total, errors in ((2, 31, 24), (3, 30, 23)):
            with self.subTest(limit=limit):
                rows, findings = csd.parse_csv(path, AS_OF)
                findings.extend(csd.audit(rows, AS_OF, crashes_limit=limit))
                summary = csd.summarize(rows, findings, csd.verdicts(rows, findings))
                self.assertEqual(summary["findings"], total)
                self.assertEqual(summary["errors"], errors)
                if limit == 2:
                    hits = by_rule(findings, "high-crashes")
                    self.assertEqual(len(hits), 1)
                    self.assertIn("Mountain West Transport", hits[0].message)


class TestVerdictsExport(unittest.TestCase):
    def test_sample_export_contents_and_stdout(self):
        sample = os.path.join(EXAMPLES, "carrier-safety.csv")
        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "verdicts.csv")
            stdout = io.StringIO()
            with redirect_stdout(stdout):
                code = csd.main([sample, "--verdicts-out", output,
                                 "--as-of", "2026-11-18", "--check"])
            self.assertEqual(code, 1)
            with open(output, newline="", encoding="utf-8") as handle:
                reader = csv.DictReader(handle)
                records = list(reader)
                self.assertEqual(reader.fieldnames, [
                    "carrier", "mc", "operation_type", "verdict", "errors", "warnings"])
            self.assertEqual(len(records), 26)
            self.assertEqual(records[0], {
                "carrier": "Blue Ridge Freight", "mc": "MC123456",
                "operation_type": "general", "verdict": "HOLD", "errors": "1", "warnings": "0"})
            original = io.StringIO()
            with redirect_stdout(original):
                csd.main([sample, "--as-of", "2026-11-18", "--check"])
            self.assertEqual(stdout.getvalue(), original.getvalue())

    def test_csv_quotes_names_and_preserves_unicode(self):
        # Use csv.writer to construct a valid name containing commas and quotes.
        buffer = io.StringIO()
        writer = csv.writer(buffer)
        writer.writerow(next(csv.reader([HEADER])))
        values = next(csv.reader([row()]))
        values[0] = 'Café, "Fast" Freight'
        writer.writerow(values)
        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "verdicts.csv")
            code, _ = run_main(buffer.getvalue(), ["--verdicts-out", output,
                                                  "--as-of", "2026-11-18"])
            self.assertEqual(code, 0)
            with open(output, newline="", encoding="utf-8") as handle:
                self.assertEqual(next(csv.DictReader(handle))["carrier"], values[0])

    def test_header_only_input_exports_header(self):
        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "verdicts.csv")
            code, _ = run_main(HEADER, ["--verdicts-out", output])
            self.assertEqual(code, 0)
            with open(output, newline="", encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0], [
                "carrier", "mc", "operation_type", "verdict", "errors", "warnings"])

    def test_json_and_report_file_work_with_csv_export(self):
        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "verdicts.csv")
            report = os.path.join(directory, "report.json")
            code, stdout = run_main(HEADER + row(), ["--verdicts-out", output,
                "--out", report, "--json", "--check", "--as-of", "2026-11-18"])
            self.assertEqual(code, 0)
            self.assertEqual(stdout, "")
            with open(report, encoding="utf-8") as handle:
                self.assertEqual(json.load(handle)["verdicts"][0]["verdict"], "PASS")
            self.assertTrue(os.path.isfile(output))

    def test_export_io_error_returns_two(self):
        with tempfile.TemporaryDirectory() as directory:
            code, _ = run_main(HEADER + row(), ["--verdicts-out", directory])
            self.assertEqual(code, 2)

    def test_report_and_csv_cannot_overwrite_each_other(self):
        with tempfile.TemporaryDirectory() as directory:
            output = os.path.join(directory, "report.csv")
            code, _ = run_main(HEADER + row(), ["--verdicts-out", output, "--out", output])
            self.assertEqual(code, 2)
            self.assertFalse(os.path.exists(output))


class TestHighestOutOfServiceRate(unittest.TestCase):
    def render(self, content):
        rows, findings = audit(content)
        summary = csd.summarize(rows, findings, csd.verdicts(rows, findings))
        return csd.render_text(rows, findings, summary)

    def test_sample_names_highest_rate_and_inspections(self):
        with open(os.path.join(EXAMPLES, "carrier-safety.csv"), encoding="utf-8") as handle:
            text = self.render(handle.read())
        self.assertIn("Highest out-of-service rate: Mountain West Transport "
                      "(MC567890): 31.5%, 60 inspections", text)
        self.assertEqual(text.count("Highest out-of-service rate:"), 1)

    def test_missing_and_invalid_rates_omit_line(self):
        for content in (HEADER, HEADER + row(oos=""), HEADER + row(oos="invalid")):
            with self.subTest(content=content):
                self.assertNotIn("Highest out-of-service rate:", self.render(content))

    def test_zero_is_a_recorded_rate_and_missing_inspections_are_explicit(self):
        text = self.render(HEADER + row(oos="0", inspections=""))
        self.assertIn("Highest out-of-service rate: Acme Freight (MC123456): "
                      "0%, n/a inspections", text)

    def test_highest_is_selected_numerically_not_as_text(self):
        text = self.render(HEADER + row(carrier="Lower", mc="MC1", oos="9")
                           + row(carrier="Higher", mc="MC2", oos="31.50", inspections="60")
                           + row(carrier="Missing", mc="MC3", oos=""))
        self.assertIn("Highest out-of-service rate: Higher (MC2): "
                      "31.5%, 60 inspections", text)

    def test_tied_rates_keep_first_input_row(self):
        text = self.render(HEADER + row(carrier="First", mc="MC1", oos="10")
                           + row(carrier="Second", mc="MC2", oos="10"))
        self.assertIn("Highest out-of-service rate: First (MC1)", text)

    def test_rendering_does_not_change_json(self):
        rows, findings = audit(HEADER + row(oos="31.5"))
        summary = csd.summarize(rows, findings, csd.verdicts(rows, findings))
        before = csd.render_json(rows, findings, summary)
        csd.render_text(rows, findings, summary)
        self.assertEqual(csd.render_json(rows, findings, summary), before)


class TestWorstCarriers(unittest.TestCase):
    def render(self, content):
        rows, findings = audit(content)
        entries = csd.verdicts(rows, findings)
        summary = csd.summarize(rows, findings, entries)
        return csd.render_text(rows, findings, summary), summary

    def test_sample_top_five_order(self):
        with open(os.path.join(EXAMPLES, "carrier-safety.csv"), encoding="utf-8") as handle:
            text, _ = self.render(handle.read())
        table = text.split("Carriers with the most errors:\n", 1)[1].splitlines()
        self.assertEqual(len(table), 6)
        expected = [("Empire State Movers", 2), ("Gulf Coast Carriers", 2),
                    ("Lone Star Logistics", 2), ("Sunshine State Tours", 2),
                    ("Badger State Lines", 1)]
        for line, (name, errors) in zip(table[1:], expected):
            self.assertTrue(line.startswith(name), line)
            self.assertEqual(int(line.split()[-2]), errors)

    def test_errors_descending_then_name_and_no_warning_only_rows(self):
        content = (HEADER + row(carrier="Zulu", mc="MC1", unsafe="90")
                   + row(carrier="Alpha", mc="MC2", unsafe="90")
                   + row(carrier="Heavy", mc="MC3", unsafe="90", hos="90")
                   + row(carrier="Warning only", mc="MC4", inspections="1")
                   + row(carrier="Clean", mc="MC5"))
        text, _ = self.render(content)
        table = text.split("Carriers with the most errors:\n", 1)[1]
        lines = table.splitlines()[1:]
        self.assertEqual([line.split()[0] for line in lines], ["Heavy", "Alpha", "Zulu"])
        self.assertNotIn("Warning only", table)
        self.assertNotIn("Clean", table)

    def test_empty_and_warning_only_inputs_omit_table(self):
        for content in (HEADER, HEADER + row(), HEADER + row(inspections="1")):
            with self.subTest(content=content):
                text, _ = self.render(content)
                self.assertNotIn("Carriers with the most errors:", text)

    def test_rendering_does_not_change_verdicts_or_json(self):
        rows, findings = audit(HEADER + row(carrier="Zulu", mc="MC1", unsafe="90")
                               + row(carrier="Alpha", mc="MC2", unsafe="90"))
        entries = csd.verdicts(rows, findings)
        summary = csd.summarize(rows, findings, entries)
        before = csd.render_json(rows, findings, summary)
        csd.render_text(rows, findings, summary)
        self.assertEqual(csd.render_json(rows, findings, summary), before)
        self.assertEqual([item["carrier"] for item in entries], ["Zulu", "Alpha"])


class TestExamples(unittest.TestCase):
    """The shipped example files."""

    def sample_path(self, name):
        return os.path.join(EXAMPLES, name)

    def test_sample_counts(self):
        rows, findings = parse(open(
            self.sample_path("carrier-safety.csv"),
            encoding="utf-8").read())
        findings.extend(csd.audit(rows, AS_OF))
        entries = csd.verdicts(rows, findings)
        summary = csd.summarize(rows, findings, entries)
        self.assertEqual(summary["carriers"], 26)
        self.assertEqual(summary["findings"], 30)
        self.assertEqual(summary["errors"], 23)
        self.assertEqual(summary["warnings"], 7)
        self.assertEqual(summary["hold"], 17)
        self.assertEqual(summary["caution"], 5)
        self.assertEqual(summary["pass"], 4)
        self.assertEqual(summary["total_inspections"], 582)
        self.assertEqual(summary["total_crashes"], 7)

    def test_sample_check_exits_one(self):
        code = csd.main([self.sample_path("carrier-safety.csv"),
                         "--as-of", "2026-11-18", "--check"])
        self.assertEqual(code, 1)

    def test_clean_passes(self):
        rows, findings = parse(open(
            self.sample_path("clean.csv"), encoding="utf-8").read())
        findings.extend(csd.audit(rows, AS_OF))
        self.assertEqual(findings, [])
        code = csd.main([self.sample_path("clean.csv"),
                         "--as-of", "2026-11-18", "--check"])
        self.assertEqual(code, 0)

    def test_warnings_only(self):
        rows, findings = parse(open(
            self.sample_path("warnings-only.csv"),
            encoding="utf-8").read())
        findings.extend(csd.audit(rows, AS_OF))
        self.assertEqual(len(findings), 3)
        self.assertEqual(
            sum(1 for item in findings if item.severity == "error"),
            0)
        code = csd.main([self.sample_path("warnings-only.csv"),
                         "--as-of", "2026-11-18", "--check"])
        self.assertEqual(code, 0)
        code = csd.main([self.sample_path("warnings-only.csv"),
                         "--as-of", "2026-11-18", "--check",
                         "--strict"])
        self.assertEqual(code, 1)

    def test_sample_oos_limit_25(self):
        rows, findings = parse(open(
            self.sample_path("carrier-safety.csv"),
            encoding="utf-8").read())
        findings.extend(csd.audit(rows, AS_OF,
                                  oos_limit=Decimal("25")))
        self.assertEqual(len(findings), 28)
        self.assertEqual(
            sum(1 for item in findings if item.severity == "warning"),
            5)

    def test_sample_min_inspections_1(self):
        rows, findings = parse(open(
            self.sample_path("carrier-safety.csv"),
            encoding="utf-8").read())
        findings.extend(csd.audit(rows, AS_OF, min_inspections=1))
        self.assertEqual(len(findings), 29)
        self.assertEqual(
            sum(1 for item in findings if item.severity == "warning"),
            6)


if __name__ == "__main__":
    unittest.main()
