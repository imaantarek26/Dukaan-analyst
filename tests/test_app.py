from pathlib import Path

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from analyst.data import prepare, read_csv
from analyst.engine import Plan, PlanError, run
from analyst.insights import compare, complete_months, forecast
from analyst.planner import llm_plan, rule_plan
from analyst.report import build

ROOT = Path(__file__).parent.parent
shop = prepare(read_csv(ROOT / "data" / "sample_sales.csv"))


def test_columns_detected():
    assert (shop.date, shop.money, shop.units) == ("date", "sales", "quantity")
    assert shop.groups == ["product", "city"]


def test_total_matches_pandas():
    assert run(Plan(operation="total"), shop)["answer"] == f"{shop.df.sales.sum():,.0f}"


def test_top_city_matches_pandas():
    result = run(Plan(operation="top", group="city"), shop)
    assert result["points"][0][0] == shop.df.groupby("city").sales.sum().idxmax()


@pytest.mark.parametrize("plan", [
    Plan(operation="total", value="profit"), Plan(operation="top"),
    Plan(operation="total", year=1999), Plan(operation="unsupported"),
    Plan(operation="total", filters={"city": "Paris"})])
def test_bad_plans_give_friendly_errors(plan):
    with pytest.raises(PlanError):
        run(plan, shop)


def test_file_without_dates():
    other = prepare(pd.DataFrame({"item": ["a", "b"], "amount": ["1,200", "300"]}))
    assert run(Plan(operation="total"), other)["answer"] == "1,500"
    with pytest.raises(PlanError):
        run(Plan(operation="trend"), other)


def test_report_is_pdf():
    result = run(rule_plan("top 3 products", shop), shop)
    assert build([("Total", "1")], [result]).startswith(b"%PDF")


def test_app_flow():
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.button[0].click().run()
    assert not app.exception
    for i in range(4):
        app.button(key=f"s{i}").click().run()
        assert not app.exception and app.session_state.history


def test_llm_retries_invalid_plan(monkeypatch):
    replies = iter(['{"operation": "total", "value": "profit"}', '{"operation": "total"}'])

    class Reply:
        def raise_for_status(self): pass
        def json(self): return {"message": {"content": next(replies)}}

    monkeypatch.setattr("requests.post", lambda *a, **k: Reply())
    assert llm_plan("total sales", shop).value == "sales"


def test_change_parts_add_up():
    r = compare(shop, pd.Period("2026-10"), pd.Period("2026-11"))
    assert r["from_count"] + r["from_size"] == pytest.approx(r["change"])
    for items in r["groups"].values():
        assert items


def test_unfinished_month_is_ignored():
    part = prepare(shop.df[shop.df.date <= "2026-11-10"])
    assert str(complete_months(part).month.max()) == "2026-10"


def test_forecast():
    r = forecast(shop)
    assert len(r["future"]) == 3 and r["future"][0][0] == "Dec 2026"
    assert all(low <= guess <= high for _, guess, low, high in r["future"])
    assert forecast(prepare(shop.df[shop.df.date < "2025-05-01"])) is None
