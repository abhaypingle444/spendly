"""Tests for Step 6: date filter on the profile page."""

import re
from datetime import date

import pytest

DEMO_ID = 1
FLASH_TEXT = "Start date must be before end date."


# ------------------------------------------------------------------ #
# Fixtures / helpers                                                  #
# ------------------------------------------------------------------ #

@pytest.fixture
def queries(app):
    import database.queries as queries

    return queries


@pytest.fixture
def app_module(app):
    import sys

    return sys.modules["app"]


@pytest.fixture
def empty_user_id(tmp_db, app):
    return tmp_db.create_user("Empty User", "empty@example.com", "password123")


@pytest.fixture
def dated_user_id(tmp_db, empty_user_id):
    """User with fixed-date expenses (independent of today's date)."""
    uid = empty_user_id
    add_expense(tmp_db, uid, 100.0, "Food", "2025-01-01", "first")
    add_expense(tmp_db, uid, 200.0, "Food", "2025-01-15", "mid")
    add_expense(tmp_db, uid, 300.0, "Bills", "2025-01-31", "last")
    add_expense(tmp_db, uid, 400.0, "Travel", "2025-02-10", "outside")
    return uid


def add_expense(tmp_db, user_id, amount, category, day, description="x"):
    conn = tmp_db.get_db()
    try:
        conn.execute(
            "INSERT INTO expenses (user_id, amount, category, date, description) "
            "VALUES (?, ?, ?, ?, ?)",
            (user_id, amount, category, day, description),
        )
        conn.commit()
    finally:
        conn.close()


def sign_in(client, user_id):
    with client.session_transaction() as sess:
        sess["user_id"] = user_id
        sess["user_name"] = "Someone"


def get_profile(client, user_id, date_from=None, date_to=None):
    sign_in(client, user_id)
    params = {}
    if date_from is not None:
        params["date_from"] = date_from
    if date_to is not None:
        params["date_to"] = date_to
    return client.get("/profile", query_string=params)


def html_of(response):
    return response.get_data(as_text=True)


def input_value(html, name):
    tag = re.search(r'<input[^>]*name="%s"[^>]*>' % name, html)
    assert tag, "input %s not found" % name
    value = re.search(r'value="([^"]*)"', tag.group(0))
    return value.group(1) if value else ""


def active_preset_labels(html):
    anchors = re.findall(r"<a\b[^>]*>.*?</a>", html, re.S)
    return [
        re.sub(r"<[^>]+>", "", a).strip()
        for a in anchors
        if "profile-preset-active" in a
    ]


# ------------------------------------------------------------------ #
# Query layer                                                         #
# ------------------------------------------------------------------ #

class TestQueriesFiltering:
    def test_transactions_inclusive_on_both_ends(self, queries, dated_user_id):
        txs = queries.get_recent_transactions(
            dated_user_id, date_from="2025-01-01", date_to="2025-01-31"
        )
        assert [t["description"] for t in txs] == ["last", "mid", "first"]

    def test_transactions_single_day_range(self, queries, dated_user_id):
        txs = queries.get_recent_transactions(
            dated_user_id, date_from="2025-01-15", date_to="2025-01-15"
        )
        assert [t["description"] for t in txs] == ["mid"]

    def test_transactions_only_one_bound_is_unfiltered(self, queries, dated_user_id):
        assert len(queries.get_recent_transactions(dated_user_id, date_from="2025-02-01")) == 4
        assert len(queries.get_recent_transactions(dated_user_id, date_to="2025-01-01")) == 4

    def test_transactions_limit_still_applies(self, queries, dated_user_id):
        txs = queries.get_recent_transactions(
            dated_user_id, limit=2, date_from="2025-01-01", date_to="2025-01-31"
        )
        assert [t["description"] for t in txs] == ["last", "mid"]

    def test_transactions_empty_range_returns_empty_list(self, queries, dated_user_id):
        assert queries.get_recent_transactions(
            dated_user_id, date_from="2020-01-01", date_to="2020-01-31"
        ) == []

    def test_transactions_filter_does_not_leak_other_users(
        self, queries, tmp_db, dated_user_id
    ):
        txs = queries.get_recent_transactions(
            DEMO_ID, date_from="2025-01-01", date_to="2025-01-31"
        )
        assert all(t["description"] not in ("first", "mid", "last") for t in txs)

    def test_stats_filtered_totals(self, queries, dated_user_id):
        stats = queries.get_summary_stats(
            dated_user_id, date_from="2025-01-01", date_to="2025-01-31"
        )
        assert stats["total_spent"] == 600.0
        assert stats["transaction_count"] == 3
        assert stats["top_category"] == "Bills"

    def test_stats_unfiltered_includes_everything(self, queries, dated_user_id):
        stats = queries.get_summary_stats(dated_user_id)
        assert stats["total_spent"] == 1000.0
        assert stats["transaction_count"] == 4

    def test_stats_empty_range(self, queries, dated_user_id):
        stats = queries.get_summary_stats(
            dated_user_id, date_from="2020-01-01", date_to="2020-01-31"
        )
        assert stats["total_spent"] == 0.0
        assert stats["transaction_count"] == 0
        assert stats["top_category"] == "—"

    def test_breakdown_filtered(self, queries, dated_user_id):
        cats = queries.get_category_breakdown(
            dated_user_id, date_from="2025-01-01", date_to="2025-01-31"
        )
        assert {c["name"] for c in cats} == {"Food", "Bills"}
        assert "Travel" not in {c["name"] for c in cats}
        assert sum(c["pct"] for c in cats) == 100

    def test_breakdown_pct_sums_to_100_for_awkward_split(
        self, queries, tmp_db, empty_user_id
    ):
        for cat in ("Food", "Bills", "Travel"):
            add_expense(tmp_db, empty_user_id, 100.0, cat, "2025-03-05")
        cats = queries.get_category_breakdown(
            empty_user_id, date_from="2025-03-01", date_to="2025-03-31"
        )
        assert len(cats) == 3
        assert sum(c["pct"] for c in cats) == 100

    def test_breakdown_empty_range(self, queries, dated_user_id):
        assert queries.get_category_breakdown(
            dated_user_id, date_from="2020-01-01", date_to="2020-01-31"
        ) == []

    def test_breakdown_one_bound_is_unfiltered(self, queries, dated_user_id):
        cats = queries.get_category_breakdown(dated_user_id, date_from="2025-02-01")
        assert {c["name"] for c in cats} == {"Food", "Bills", "Travel"}


# ------------------------------------------------------------------ #
# Presets                                                             #
# ------------------------------------------------------------------ #

class TestPresets:
    def test_build_presets_returns_four_labelled_dicts(self, app_module):
        presets = app_module._build_presets(date(2026, 12, 18))
        assert [p["label"] for p in presets] == [
            "This Month", "Last 3 Months", "Last 6 Months", "All Time",
        ]
        for p in presets:
            assert {"label", "date_from", "date_to"} <= set(p)

    def test_build_presets_example_values(self, app_module):
        presets = {p["label"]: p for p in app_module._build_presets(date(2026, 12, 18))}
        assert (presets["This Month"]["date_from"], presets["This Month"]["date_to"]) == (
            "2026-12-01", "2026-12-31")
        assert (presets["Last 3 Months"]["date_from"], presets["Last 3 Months"]["date_to"]) == (
            "2026-09-18", "2026-12-18")
        assert (presets["Last 6 Months"]["date_from"], presets["Last 6 Months"]["date_to"]) == (
            "2026-06-18", "2026-12-18")
        assert presets["All Time"]["date_from"] is None
        assert presets["All Time"]["date_to"] is None

    @pytest.mark.parametrize(
        "today, expected_last",
        [
            (date(2024, 2, 10), "2024-02-29"),
            (date(2026, 2, 10), "2026-02-28"),
            (date(2026, 4, 30), "2026-04-30"),
        ],
    )
    def test_this_month_ends_on_last_day(self, app_module, today, expected_last):
        presets = {p["label"]: p for p in app_module._build_presets(today)}
        assert presets["This Month"]["date_to"] == expected_last

    @pytest.mark.parametrize(
        "today, months, expected",
        [
            (date(2026, 5, 31), 3, date(2026, 2, 28)),
            (date(2024, 8, 31), 6, date(2024, 2, 29)),
            (date(2027, 1, 15), 3, date(2026, 10, 15)),
            (date(2026, 12, 18), 6, date(2026, 6, 18)),
        ],
    )
    def test_shift_months(self, app_module, today, months, expected):
        assert app_module._shift_months(today, months) == expected

    def test_build_presets_clamped_month_end(self, app_module):
        presets = {p["label"]: p for p in app_module._build_presets(date(2026, 5, 31))}
        assert presets["Last 3 Months"]["date_from"] == "2026-02-28"
        assert presets["Last 3 Months"]["date_to"] == "2026-05-31"


# ------------------------------------------------------------------ #
# Route                                                               #
# ------------------------------------------------------------------ #

class TestProfileRoute:
    def test_logged_out_with_params_redirects_to_login(self, client):
        response = client.get(
            "/profile", query_string={"date_from": "2025-01-01", "date_to": "2025-01-31"}
        )
        assert response.status_code == 302
        assert response.headers["Location"].endswith("/login")

    def test_valid_range_filters_page_data(self, client, dated_user_id):
        response = get_profile(client, dated_user_id, "2025-01-01", "2025-01-31")
        assert response.status_code == 200
        html = html_of(response)
        assert "first" in html and "mid" in html and "last" in html
        assert "outside" not in html
        assert "₹600.00" in html
        assert FLASH_TEXT not in html

    def test_range_is_inclusive_on_route(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id, "2025-01-15", "2025-01-15"))
        assert "mid" in html
        assert "first" not in html and "last" not in html

    def test_empty_range_shows_zero_totals(self, client, dated_user_id):
        response = get_profile(client, dated_user_id, "2020-01-01", "2020-01-31")
        html = html_of(response)
        assert response.status_code == 200
        assert "₹0.00" in html
        assert "—" in html
        assert "outside" not in html

    def test_unfiltered_shows_all_data(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id))
        assert all(word in html for word in ("first", "mid", "last", "outside"))
        assert "₹1,000.00" in html

    @pytest.mark.parametrize(
        "date_from, date_to",
        [
            ("2025-01-01", None),
            (None, "2025-01-31"),
            ("", ""),
            ("garbage", "2025-01-31"),
            ("2025-01-01", "not-a-date"),
            ("2026-02-30", "2026-03-10"),
            ("2025-13-01", "2025-14-01"),
            ("'; DROP TABLE expenses; --", "2025-01-31"),
        ],
    )
    def test_missing_or_invalid_dates_silently_unfiltered(
        self, client, dated_user_id, date_from, date_to
    ):
        response = get_profile(client, dated_user_id, date_from, date_to)
        html = html_of(response)
        assert response.status_code == 200
        assert "outside" in html and "first" in html
        assert FLASH_TEXT not in html
        assert 'class="flash' not in html
        assert "₹1,000.00" in html

    def test_reversed_range_flashes_error_and_is_unfiltered(
        self, client, dated_user_id
    ):
        response = get_profile(client, dated_user_id, "2025-01-31", "2025-01-01")
        html = html_of(response)
        assert response.status_code == 200
        assert FLASH_TEXT in html
        assert 'class="flash flash-error"' in html
        assert 'role="alert"' in html
        assert "outside" in html
        assert "₹1,000.00" in html
        assert active_preset_labels(html) == ["All Time"]

    def test_reversed_range_flash_does_not_persist(self, client, dated_user_id):
        get_profile(client, dated_user_id, "2025-01-31", "2025-01-01")
        html = html_of(client.get("/profile"))
        assert FLASH_TEXT not in html

    def test_equal_dates_are_valid_not_flash(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id, "2025-01-15", "2025-01-15"))
        assert FLASH_TEXT not in html

    def test_non_padded_dates_accepted_and_normalised(self, client, dated_user_id):
        response = get_profile(client, dated_user_id, "2025-1-1", "2025-1-31")
        html = html_of(response)
        assert response.status_code == 200
        assert "outside" not in html
        assert "₹600.00" in html
        assert input_value(html, "date_from") == "2025-01-01"
        assert input_value(html, "date_to") == "2025-01-31"

    def test_other_users_data_never_in_filtered_view(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id, "2025-01-01", "2025-01-31"))
        assert "Electricity bill" not in html

    def test_empty_user_with_filter_renders(self, client, empty_user_id):
        response = get_profile(client, empty_user_id, "2025-01-01", "2025-01-31")
        assert response.status_code == 200
        assert "₹0.00" in html_of(response)


# ------------------------------------------------------------------ #
# Markup                                                              #
# ------------------------------------------------------------------ #

class TestFilterMarkup:
    def test_filter_section_and_presets_present(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id))
        assert "profile-filter" in html
        assert html.count("profile-preset") >= 4
        for label in ("This Month", "Last 3 Months", "Last 6 Months", "All Time"):
            assert label in html

    def test_all_time_href_is_plain_profile(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id))
        anchors = re.findall(r"<a\b[^>]*>.*?</a>", html, re.S)
        all_time = [a for a in anchors if "All Time" in a and "profile-preset" in a]
        assert len(all_time) == 1
        assert 'href="/profile"' in all_time[0]

    def test_dated_presets_have_date_params(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id))
        anchors = re.findall(r"<a\b[^>]*>.*?</a>", html, re.S)
        for label in ("This Month", "Last 3 Months", "Last 6 Months"):
            match = [a for a in anchors if label in a and "profile-preset" in a]
            assert len(match) == 1, label
            assert "date_from=" in match[0] and "date_to=" in match[0], label

    def test_unfiltered_marks_all_time_active(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id))
        assert active_preset_labels(html) == ["All Time"]
        assert html.count('aria-current="true"') == 1
        assert "profile-range-active" not in html

    def test_form_attributes_and_empty_inputs_when_unfiltered(
        self, client, dated_user_id
    ):
        html = html_of(get_profile(client, dated_user_id))
        form = re.search(r"<form[^>]*profile[^>]*>|<form[^>]*>", html)
        assert form
        assert re.search(r'<form[^>]*method="get"[^>]*action="/profile"|'
                         r'<form[^>]*action="/profile"[^>]*method="get"', html)
        assert input_value(html, "date_from") == ""
        assert input_value(html, "date_to") == ""

    def test_inputs_echo_applied_filter(self, client, dated_user_id):
        html = html_of(get_profile(client, dated_user_id, "2025-01-01", "2025-01-31"))
        assert input_value(html, "date_from") == "2025-01-01"
        assert input_value(html, "date_to") == "2025-01-31"

    def test_custom_range_marks_form_active_without_preset(
        self, client, dated_user_id
    ):
        html = html_of(get_profile(client, dated_user_id, "2025-01-01", "2025-01-31"))
        assert "profile-range-active" in html
        assert "aria-current" not in html
        assert active_preset_labels(html) == []

    def test_matching_preset_range_marks_that_preset_active(
        self, client, dated_user_id, app_module
    ):
        presets = {p["label"]: p for p in app_module._build_presets(date.today())}
        p = presets["This Month"]
        html = html_of(get_profile(client, dated_user_id, p["date_from"], p["date_to"]))
        assert active_preset_labels(html) == ["This Month"]
        assert html.count('aria-current="true"') == 1
        assert "profile-range-active" not in html

    @pytest.mark.parametrize("label", ["Last 3 Months", "Last 6 Months"])
    def test_other_dated_preset_active_when_range_matches(
        self, client, dated_user_id, app_module, label
    ):
        presets = {p["label"]: p for p in app_module._build_presets(date.today())}
        p = presets[label]
        html = html_of(get_profile(client, dated_user_id, p["date_from"], p["date_to"]))
        assert active_preset_labels(html) == [label]
        assert html.count('aria-current="true"') == 1

    def test_rupee_symbol_and_no_dollar(self, client, dated_user_id):
        for args in ((None, None), ("2025-01-01", "2025-01-31"), ("2020-01-01", "2020-01-02")):
            html = html_of(get_profile(client, dated_user_id, *args))
            assert "₹" in html
            assert "$" not in html


# ------------------------------------------------------------------ #
# Seeded demo user                                                    #
# ------------------------------------------------------------------ #

class TestDemoUserFilter:
    def test_demo_unfiltered_totals(self, client):
        html = html_of(get_profile(client, DEMO_ID))
        assert "₹7,849.50" in html
        assert "Bills" in html

    def test_demo_first_five_days_of_month(self, client, queries):
        today = date.today()
        start = today.replace(day=1).isoformat()
        end = today.replace(day=5).isoformat()
        stats = queries.get_summary_stats(DEMO_ID, date_from=start, date_to=end)
        assert stats["total_spent"] == 4150.0
        assert stats["transaction_count"] == 3
        assert stats["top_category"] == "Bills"
        cats = queries.get_category_breakdown(DEMO_ID, date_from=start, date_to=end)
        assert [c["name"] for c in cats] == ["Bills", "Transport", "Food"]
        assert sum(c["pct"] for c in cats) == 100

        html = html_of(get_profile(client, DEMO_ID, start, end))
        assert "₹4,150.00" in html
        assert "₹7,849.50" not in html

    def test_demo_unfiltered_stats_via_queries(self, queries):
        stats = queries.get_summary_stats(DEMO_ID)
        assert stats["total_spent"] == 7849.5
        assert stats["transaction_count"] == 8
        assert stats["top_category"] == "Bills"
