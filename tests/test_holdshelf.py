import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from holdshelf.catalog import Catalog, Hold
from holdshelf.server import ShelfApp


class HoldShelfTests(unittest.TestCase):
    def setUp(self):
        self.app = ShelfApp(Catalog([
            Hold("H-1042", "The Thursday Murder Club", "Maya Chen", "2026-11-02", "ready", "555-0142"),
            Hold("H-1048", "Braiding Sweetgrass", "Luis Ortega", "2026-11-16", "ready", None),
        ]))

    def test_health(self):
        status, body = self.app.handle("GET", "/api/health")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"status": "ok"})

    def test_lists_holds_and_keeps_a_missing_phone_as_null(self):
        status, body = self.app.handle("GET", "/api/holds")
        self.assertEqual(status, 200)
        by_id = {hold["id"]: hold for hold in body["holds"]}
        self.assertEqual(by_id["H-1042"]["title"], "The Thursday Murder Club")
        self.assertEqual(by_id["H-1042"]["status"], "ready")
        self.assertIsNone(by_id["H-1048"]["phone"])

    def test_pickup_marks_the_hold_and_rejects_a_second_pickup(self):
        status, body = self.app.handle("POST", "/api/holds/H-1042/pickup")
        self.assertEqual(status, 200)
        self.assertEqual(body["hold"]["status"], "picked-up")
        status, body = self.app.handle("POST", "/api/holds/H-1042/pickup")
        self.assertEqual(status, 409)
        self.assertIn("already picked up", body["error"])

    def test_unknown_hold_returns_404(self):
        status, body = self.app.handle("POST", "/api/holds/H-0000/pickup")
        self.assertEqual(status, 404)
        self.assertIn("H-0000", body["error"])

    def test_page_loads_the_hold_api(self):
        status, page = self.app.handle("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("Hold shelf", page)
        self.assertIn("/api/holds", page)
        self.assertIn("/api/health", page)

    def test_unknown_path_returns_404(self):
        status, body = self.app.handle("GET", "/api/other")
        self.assertEqual(status, 404)
        self.assertIn("error", body)


TODAY = date(2026, 11, 18)
OVERDUE_KEYS = {"id", "title", "patron", "readySince", "phone", "daysWaiting"}


def ready_hold(hold_id, ready_since, phone="555-0100", title="Title", patron="Patron", status="ready"):
    return Hold(hold_id, title, patron, ready_since, status, phone)


class OverdueCatalogTests(unittest.TestCase):
    def overdue(self, holds, window=7):
        return Catalog(holds).list_overdue_holds(window, today=TODAY)

    def test_lists_a_long_waiting_hold_with_days_waiting_and_phone(self):
        items = self.overdue([ready_hold("H-1042", "2026-11-02", "555-0142")])
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["id"], "H-1042")
        self.assertEqual(items[0]["daysWaiting"], 16)
        self.assertEqual(items[0]["phone"], "555-0142")

    def test_seed_data_lists_only_h1042_with_window_7(self):
        items = Catalog().list_overdue_holds(7, today=TODAY)
        self.assertEqual([item["id"] for item in items], ["H-1042"])

    def test_skips_recent_and_picked_up_holds(self):
        items = self.overdue([
            ready_hold("H-1048", "2026-11-16"),
            ready_hold("H-0991", "2026-10-28", status="picked-up"),
        ])
        self.assertEqual(items, [])

    def test_exactly_the_window_is_excluded_and_one_day_more_is_included(self):
        items = self.overdue([
            ready_hold("H-7", "2026-11-11"),
            ready_hold("H-8", "2026-11-10"),
        ])
        self.assertEqual([item["id"] for item in items], ["H-8"])
        self.assertEqual(items[0]["daysWaiting"], 8)

    def test_missing_or_blank_ready_since_is_left_out_without_error(self):
        items = self.overdue([
            ready_hold("H-N", None),
            ready_hold("H-E", ""),
            ready_hold("H-W", "   "),
            ready_hold("H-OK", "2026-11-02"),
        ])
        self.assertEqual([item["id"] for item in items], ["H-OK"])

    def test_unparseable_ready_since_is_left_out_and_others_are_returned(self):
        items = self.overdue([
            ready_hold("H-A", "soon"),
            ready_hold("H-B", "11/02/2026"),
            ready_hold("H-OK", "2026-11-02"),
        ])
        self.assertEqual([item["id"] for item in items], ["H-OK"])

    def test_ready_since_later_than_today_is_left_out(self):
        self.assertEqual(self.overdue([ready_hold("H-F", "2026-11-20")]), [])

    def test_blank_phone_is_not_found(self):
        for phone in (None, "", "   "):
            with self.subTest(phone=phone):
                items = self.overdue([ready_hold("H-P", "2026-11-02", phone)])
                self.assertEqual(items[0]["phone"], "Not Found")

    def test_blank_title_and_patron_are_not_found(self):
        for value in (None, "", "   "):
            with self.subTest(value=value):
                items = self.overdue([ready_hold("H-T", "2026-11-02", title=value, patron=value)])
                self.assertEqual(items[0]["title"], "Not Found")
                self.assertEqual(items[0]["patron"], "Not Found")

    def test_sorts_by_days_waiting_descending_then_id(self):
        items = self.overdue([
            ready_hold("H-B", "2026-11-05"),
            ready_hold("H-C", "2026-10-20"),
            ready_hold("H-A", "2026-11-05"),
        ])
        self.assertEqual([item["id"] for item in items], ["H-C", "H-A", "H-B"])

    def test_no_qualifying_hold_returns_an_empty_list(self):
        self.assertEqual(self.overdue([ready_hold("H-1", "2026-11-17")]), [])
        self.assertEqual(self.overdue([]), [])

    def test_item_has_exactly_the_six_keys_and_no_status(self):
        items = self.overdue([ready_hold("H-1", "2026-11-02")])
        self.assertEqual(set(items[0]), OVERDUE_KEYS)
        self.assertNotIn("status", items[0])

    def test_list_holds_is_unchanged_by_the_overdue_query(self):
        catalog = Catalog([
            ready_hold("H-1", "2026-11-02", None),
            ready_hold("H-2", None, ""),
        ])
        before = catalog.list_holds()
        catalog.list_overdue_holds(7, today=TODAY)
        self.assertEqual(catalog.list_holds(), before)
        self.assertIsNone(before[0]["phone"])
        self.assertIn("status", before[0])
        self.assertNotIn("daysWaiting", before[0])


WINDOW_MESSAGE = "window must be a whole number from 1 to 365."


class WindowParsingTests(unittest.TestCase):
    def parse(self, query):
        return ShelfApp._parse_window(query)

    def test_absent_window_defaults_to_7(self):
        self.assertEqual(self.parse(""), (7, None))

    def test_explicit_window_is_read(self):
        self.assertEqual(self.parse("window=7"), (7, None))
        self.assertEqual(self.parse("window=30"), (30, None))

    def test_edges_are_accepted(self):
        self.assertEqual(self.parse("window=1"), (1, None))
        self.assertEqual(self.parse("window=365"), (365, None))

    def test_leading_zeros_are_read_as_the_number(self):
        self.assertEqual(self.parse("window=007"), (7, None))

    def test_other_parameters_are_ignored(self):
        self.assertEqual(self.parse("window=10&foo=bar"), (10, None))
        self.assertEqual(self.parse("foo=bar"), (7, None))

    def test_out_of_range_and_non_integer_values_are_rejected(self):
        for query in ("window=0", "window=-1", "window=366", "window=abc",
                      "window=7.5", "window=", "window"):
            with self.subTest(query=query):
                self.assertEqual(self.parse(query), (None, WINDOW_MESSAGE))

    def test_odd_forms_are_rejected_without_an_exception(self):
        for query in ("window=+7", "window=%207", "window=7%20", "window=7&window=8",
                      "window=1_0", "window=%D9%A7", "window=7%0A", "window=" + "9" * 4400,
                      "window=00000000007", "window=%ZZ"):
            with self.subTest(query=query[:30]):
                self.assertEqual(self.parse(query), (None, WINDOW_MESSAGE))

    def test_rejection_message_does_not_echo_the_input(self):
        for query in ("window=abc", "window=" + "9" * 50, "window=7&window=secret"):
            with self.subTest(query=query[:30]):
                _, message = self.parse(query)
                self.assertEqual(message, WINDOW_MESSAGE)
                self.assertNotIn("abc", message)
                self.assertNotIn("secret", message)
                self.assertNotIn("9999", message)


class SpyCatalog(Catalog):
    """Catalog that records any overdue read."""

    def __init__(self, holds=None):
        super().__init__(holds)
        self.overdue_calls = 0

    def list_overdue_holds(self, window_days, today=None):
        self.overdue_calls += 1
        return super().list_overdue_holds(window_days, today=today)


class OverdueEndpointTests(unittest.TestCase):
    def seed_app(self, **kwargs):
        return ShelfApp(Catalog(), today=TODAY, **kwargs)

    def get(self, app, query=""):
        target = "/api/holds/overdue" + (("?" + query) if query else "")
        return app.handle("GET", target)

    def test_default_window_lists_h1042_with_days_waiting_and_phone(self):
        status, body = self.get(self.seed_app())
        self.assertEqual(status, 200)
        self.assertEqual(body["windowDays"], 7)
        by_id = {hold["id"]: hold for hold in body["holds"]}
        self.assertEqual(by_id["H-1042"]["daysWaiting"], 16)
        self.assertEqual(by_id["H-1042"]["phone"], "555-0142")

    def test_default_window_leaves_out_recent_and_picked_up_holds(self):
        _, body = self.get(self.seed_app())
        ids = [hold["id"] for hold in body["holds"]]
        self.assertNotIn("H-1048", ids)
        self.assertNotIn("H-0991", ids)

    def test_window_1_includes_a_hold_with_no_phone_as_not_found(self):
        status, body = self.get(self.seed_app(), "window=1")
        self.assertEqual(status, 200)
        self.assertEqual(body["windowDays"], 1)
        by_id = {hold["id"]: hold for hold in body["holds"]}
        self.assertEqual(by_id["H-1048"]["phone"], "Not Found")

    def test_exactly_7_days_is_excluded_and_8_days_is_included(self):
        app = ShelfApp(Catalog([ready_hold("H-7", "2026-11-11"), ready_hold("H-8", "2026-11-10")]), today=TODAY)
        _, body = self.get(app, "window=7")
        self.assertEqual([hold["id"] for hold in body["holds"]], ["H-8"])

    def test_bad_windows_return_the_fixed_400_without_patron_or_phone(self):
        app = self.seed_app()
        for query in ("window=0", "window=-1", "window=366", "window=abc", "window=7.5",
                      "window=", "window=+7", "window=7&window=8"):
            with self.subTest(query=query):
                status, body = self.get(app, query)
                self.assertEqual(status, 400)
                self.assertEqual(body, {"error": WINDOW_MESSAGE})
                text = str(body)
                self.assertNotIn("Maya", text)
                self.assertNotIn("555", text)

    def test_bad_window_does_not_read_the_catalog(self):
        catalog = SpyCatalog()
        app = ShelfApp(catalog, today=TODAY)
        for query in ("window=0", "window=abc", "window=7&window=8", "window="):
            with self.subTest(query=query):
                status, _ = self.get(app, query)
                self.assertEqual(status, 400)
        self.assertEqual(catalog.overdue_calls, 0)
        status, _ = self.get(app, "window=7")
        self.assertEqual(status, 200)
        self.assertEqual(catalog.overdue_calls, 1)

    def test_large_window_returns_an_empty_list(self):
        status, body = self.get(self.seed_app(), "window=365")
        self.assertEqual(status, 200)
        self.assertEqual(body, {"windowDays": 365, "holds": []})

    def test_sorts_by_days_waiting_descending_then_id(self):
        app = ShelfApp(Catalog([
            ready_hold("H-B", "2026-11-05"),
            ready_hold("H-C", "2026-10-20"),
            ready_hold("H-A", "2026-11-05"),
        ]), today=TODAY)
        _, body = self.get(app)
        self.assertEqual([hold["id"] for hold in body["holds"]], ["H-C", "H-A", "H-B"])

    def test_picked_up_hold_leaves_the_overdue_list(self):
        app = self.seed_app()
        _, before = self.get(app)
        self.assertIn("H-1042", [hold["id"] for hold in before["holds"]])
        status, _ = app.handle("POST", "/api/holds/H-1042/pickup")
        self.assertEqual(status, 200)
        _, after = self.get(app)
        self.assertNotIn("H-1042", [hold["id"] for hold in after["holds"]])

    def test_all_holds_list_is_the_same_before_and_after_the_overdue_query(self):
        app = self.seed_app()
        _, before = app.handle("GET", "/api/holds")
        self.get(app)
        self.get(app, "window=0")
        _, after = app.handle("GET", "/api/holds")
        self.assertEqual(before, after)
        by_id = {hold["id"]: hold for hold in after["holds"]}
        self.assertIsNone(by_id["H-1048"]["phone"])
        self.assertNotIn("daysWaiting", by_id["H-1048"])

    def test_today_can_be_omitted_a_date_or_a_callable(self):
        status, _ = self.get(ShelfApp(Catalog()))
        self.assertEqual(status, 200)
        for today in (TODAY, lambda: TODAY):
            with self.subTest(today=type(today).__name__):
                status, body = self.get(ShelfApp(Catalog(), today=today))
                self.assertEqual(status, 200)
                by_id = {hold["id"]: hold for hold in body["holds"]}
                self.assertEqual(by_id["H-1042"]["daysWaiting"], 16)
                self.assertEqual(by_id["H-1042"]["phone"], "555-0142")

    def test_callable_today_is_resolved_once_per_request(self):
        calls = []

        def today():
            calls.append(1)
            return TODAY

        app = ShelfApp(Catalog(), today=today)
        self.get(app)
        self.assertEqual(len(calls), 1)

    def test_overdue_path_variants_keep_the_existing_404(self):
        app = self.seed_app()
        status, body = app.handle("POST", "/api/holds/overdue/pickup")
        self.assertEqual(status, 404)
        self.assertIn("overdue", body["error"])
        status, body = app.handle("GET", "/api/holds/overdue/")
        self.assertEqual(status, 404)
        self.assertEqual(body, {"error": "That page or hold was not found."})

    def test_unparseable_ready_since_still_gives_200_for_the_other_holds(self):
        app = ShelfApp(Catalog([ready_hold("H-A", "soon"), ready_hold("H-OK", "2026-11-02")]), today=TODAY)
        status, body = self.get(app)
        self.assertEqual(status, 200)
        self.assertEqual([hold["id"] for hold in body["holds"]], ["H-OK"])


class DeskPageTests(unittest.TestCase):
    """Markup-string checks only (DR-6). The page script is checked by the manual checklist."""

    def setUp(self):
        status, self.page = ShelfApp(Catalog(), today=TODAY).handle("GET", "/")
        self.assertEqual(status, 200)

    def test_page_names_the_overdue_api_and_the_agreed_texts(self):
        for text in (
            "/api/holds/overdue",
            "Holds waiting more than",
            "No holds have waited more than",
            "Not Found",
        ):
            with self.subTest(text=text):
                self.assertIn(text, self.page)

    def test_window_input_has_the_agreed_bounds_and_default(self):
        self.assertIn('id="window-days"', self.page)
        self.assertIn('type="number"', self.page)
        self.assertIn('min="1"', self.page)
        self.assertIn('max="365"', self.page)
        self.assertIn('step="1"', self.page)
        self.assertIn('value="7"', self.page)

    def test_page_keeps_the_existing_list_and_pickup_calls(self):
        for text in ("Hold shelf", "/api/holds", "/api/health", "/pickup", "Mark picked up"):
            with self.subTest(text=text):
                self.assertIn(text, self.page)

    def test_page_shares_one_refresh_and_renders_with_text_content(self):
        self.assertIn("refreshActiveView", self.page)
        self.assertIn("textContent", self.page)
        self.assertIn("lastLoadedWindow", self.page)
        self.assertIn("requestCounter", self.page)

    def test_page_does_not_use_innerhtml_or_console_output(self):
        for text in ("innerHTML", "console."):
            with self.subTest(text=text):
                self.assertNotIn(text, self.page)

    def test_page_shows_the_overdue_columns(self):
        for text in ("Days waiting", "Phone", "Ready since"):
            with self.subTest(text=text):
                self.assertIn(text, self.page)


if __name__ == "__main__":
    unittest.main()
