import copy
import tempfile
import unittest
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from calendar_core import (BERLIN, COUNTRIES, HEADERS, classify, load_calendar, monday,
                           next_monday, normalize_calendar, publication_lock, publication_week, render_cards, weekly_due)
from news_core import NewsError

NOW = datetime(2026, 11, 13, 12, tzinfo=BERLIN)
WEEK = date(2026, 11, 16)


def event(name="CPI (YoY)", currency="GBP", country="United Kingdom", at="2026-11-18T07:00:00+00:00", **values):
    return dict(source_event=name, currency=currency, country=country, at=at,
                source_url="https://www.investing.com/economic-calendar/", **values)


def payload(events):
    return dict(week_start=WEEK.isoformat(), verified_at=NOW.isoformat(),
                coverage_complete=True, checked_currencies=list(COUNTRIES), events=events)


class CalendarTests(unittest.TestCase):
    def test_only_required_high_groups(self):
        for name in ("Unemployment Rate", "ADP Nonfarm Employment Change", "Average Earnings",
                     "Initial Jobless Claims", "FOMC Meeting Minutes", "Fed Interest Rate Statement",
                     "Interest Rate Press Conference", "Inflation Expectations", "PPI", "PCE", "Holiday",
                     "Private Nonfarm Payrolls", "Government Nonfarm Payrolls"):
            with self.subTest(name=name):
                self.assertIsNone(classify(name, "USD"))
        self.assertEqual(classify("Fed Interest Rate Decision", "USD"), "Interest Rate")
        self.assertEqual(classify("Nonfarm Payrolls", "USD"), "NFP")
        self.assertIsNone(classify("Nonfarm Payrolls", "CAD"))

    def test_euro_zone_only_and_eight_currency_limit(self):
        entries = [
            event(currency="EUR", country="Germany"), event(currency="EUR", country="France"),
            event(currency="EUR", country="Euro Zone"), event(currency="CNY", country="China"),
        ]
        rows = normalize_calendar(payload(entries), WEEK, now=NOW)["events"]
        self.assertEqual([(r["currency"], r["event"]) for r in rows], [("EUR", "CPI")])

    def test_merges_variants_and_prefers_headline_yoy(self):
        entries = [
            event("Trimmed CPI (YoY)", forecast="1.8%", previous="1.9%"),
            event("Median CPI (YoY)", forecast="2.0%", previous="2.1%"),
            event("Core CPI (YoY)", forecast="2.8%", previous="2.6%"),
            event("CPI (MoM)", forecast="-0.4%", previous="0.1%"),
            event("CPI (YoY)", forecast=None, previous="3.5%"),
            event("CPI (YoY)", forecast=None, previous="3.5%"),
        ]
        rows = normalize_calendar(payload(entries), WEEK, now=NOW)["events"]
        self.assertEqual(len(rows), 1)
        self.assertEqual((rows[0]["event"], rows[0]["forecast"], rows[0]["previous"]), ("CPI", "—", "3.5%"))

    def test_japan_converts_to_next_berlin_day(self):
        entry = event("National CPI (YoY)", "JPY", "Japan", "2026-11-19T23:30:00+00:00")
        row = normalize_calendar(payload([entry]), WEEK, now=NOW)["events"][0]
        self.assertEqual((row["date"], row["time"]), ("2026-11-20", "00:30"))

    def test_tokyo_cpi_is_excluded_but_other_japan_releases_remain(self):
        regional = [event(name, "JPY", "Japan", "2026-11-19T23:30:00+00:00")
                    for name in ("Tokyo CPI (YoY)", "Tokyo Core CPI y/y", "TOKYO CPI m/m",
                                 "CPI Tokyo Ex Food and Energy (YoY)", "Tokio CPI (YoY)")]
        national = event("National CPI (YoY)", "JPY", "Japan", "2026-11-18T23:30:00+00:00")
        rows = normalize_calendar(payload(regional + [national]), WEEK, now=NOW)["events"]
        self.assertEqual([(r["date"], r["source_event"]) for r in rows],
                         [("2026-11-19", "National CPI (YoY)")])
        cards = render_cards(normalize_calendar(payload(regional), WEEK, now=NOW))
        self.assertTrue(all(card["description"] == "No news" for card in cards))
        self.assertIsNone(classify("BOJ Core CPI y/y", "JPY"))
        self.assertEqual(classify("BoJ Interest Rate Decision", "JPY"), "Interest Rate")

    def test_regular_headline_cpi_for_all_eight_currencies(self):
        labels = {"USD": "CPI (YoY) (Oct)", "EUR": "CPI Flash Estimate y/y",
                  "GBP": "CPI (MoM)", "JPY": "National CPI (YoY)",
                  "CHF": "CPI m/m", "CAD": "CPI y/y", "AUD": "CPI y/y", "NZD": "CPI q/q"}
        for currency, name in labels.items():
            with self.subTest(currency=currency, name=name):
                self.assertEqual(classify(name, currency), "CPI")
        self.assertEqual(classify("HICP (YoY)", "EUR"), "CPI")
        self.assertEqual(classify("Consumer Price Index (YoY)", "USD"), "CPI")
        self.assertEqual(classify("Final CPI y/y", "EUR"), "CPI")

    def test_nonstandard_cpi_cannot_create_a_standalone_news_item(self):
        for currency in COUNTRIES:
            for name in ("Core CPI (YoY)", "Trimmed Mean CPI m/m", "Median CPI y/y",
                         "Common CPI y/y", "BOJ Core CPI y/y", "Tokyo CPI y/y",
                         "Cleveland CPI y/y", "CPI (Tokyo)", "CPI Expectations",
                         "CPI Ex Food and Energy (YoY)", "Sticky Price CPI", "CPIH y/y"):
                with self.subTest(currency=currency, name=name):
                    self.assertIsNone(classify(name, currency))
        rows = normalize_calendar(payload([
            event("Core CPI (YoY)"), event("Trimmed CPI (YoY)"),
            event("BOJ Core CPI y/y", "JPY", "Japan")]), WEEK, now=NOW)["events"]
        self.assertEqual(rows, [])

    def test_rejects_unchecked_stale_and_naive_data(self):
        for change in (
            {"coverage_complete": False}, {"checked_currencies": ["USD"]},
            {"verified_at": (NOW - timedelta(hours=25)).isoformat()},
            {"verified_at": "2026-11-13T12:00:00"},
            {"week_start": "2026-11-09"},
        ):
            raw = payload([])
            raw.update(change)
            with self.subTest(change=change), self.assertRaises(NewsError):
                normalize_calendar(raw, WEEK, now=NOW)
        with self.assertRaises(NewsError):
            normalize_calendar(payload([event(at="2026-11-18T07:00:00")]), WEEK, now=NOW)

    def test_no_matching_events_produces_five_no_news_cards(self):
        cards = render_cards(normalize_calendar(payload([]), WEEK, now=NOW))
        self.assertEqual(len(cards), 5)
        self.assertEqual(cards[0]["title"], "Monday, 16 November")
        self.assertEqual(cards[-1]["title"], "Friday, 20 November")
        self.assertTrue(all(card["description"] == "No news" for card in cards))

    def test_columns_values_and_alignment(self):
        entries = [event(forecast="-0.40%", previous="68K"),
                   event("Interest Rate Decision", "CAD", "Canada", "2026-11-19T13:30:00+00:00",
                         forecast="1.25%", previous="3.8%")]
        cards = render_cards(normalize_calendar(payload(entries), WEEK, now=NOW))
        tables = [c["description"].splitlines() for c in cards if c["description"] != "No news"]
        for table in tables:
            self.assertEqual(tuple(table[1].split()), HEADERS)
            self.assertNotIn("|", table[1])
        self.assertEqual(tables[0][1], tables[1][1])
        self.assertIn("-0.40%", cards[2]["description"])
        self.assertIn("68K", cards[2]["description"])

    def test_weekly_timing_catchup_and_duplicate_guard(self):
        self.assertFalse(weekly_due(datetime(2026, 11, 15, 11, 59, tzinfo=BERLIN), {}))
        self.assertTrue(weekly_due(datetime(2026, 11, 15, 12, 0, tzinfo=BERLIN), {}))
        self.assertTrue(weekly_due(datetime(2026, 11, 15, 21, 0, tzinfo=BERLIN), {}))
        sent = {"last_sent_week": "2026-11-16"}
        self.assertFalse(weekly_due(datetime(2026, 11, 15, 12, 0, tzinfo=BERLIN), sent))
        self.assertFalse(weekly_due(datetime(2026, 11, 16, 0, 5, tzinfo=BERLIN), sent))
        self.assertTrue(weekly_due(datetime(2026, 11, 16, 0, 5, tzinfo=BERLIN), {}))
        self.assertFalse(weekly_due(datetime(2026, 11, 17, 0, 0, tzinfo=BERLIN), {}))
        self.assertFalse(weekly_due(datetime(2026, 11, 14, 23, 0, tzinfo=BERLIN), {}))

    def test_summer_time_and_year_boundary(self):
        for day, utc_hour in ((datetime(2026, 11, 15, tzinfo=timezone.utc), 11),
                              (datetime(2027, 3, 28, tzinfo=timezone.utc), 10),
                              (datetime(2027, 10, 31, tzinfo=timezone.utc), 11)):
            self.assertTrue(weekly_due(day.replace(hour=utc_hour), {}))
            self.assertFalse(weekly_due(day.replace(hour=utc_hour-1, minute=59), {}))
        self.assertEqual(publication_week(date(2027, 1, 3)), date(2027, 1, 4))
        self.assertEqual(publication_week(date(2027, 1, 4)), date(2027, 1, 4))
        self.assertEqual(next_monday(date(2026, 12, 31)), date(2027, 1, 4))
        self.assertEqual(monday(date(2027, 1, 1)), date(2026, 12, 28))

    def test_lock_prevents_two_senders_and_releases(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "state.lock"
            with publication_lock(path):
                with self.assertRaises(NewsError):
                    with publication_lock(path):
                        self.fail("Zweiter Sender darf nicht eintreten.")
            with publication_lock(path):
                pass
