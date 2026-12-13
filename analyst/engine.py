"""The plan format and the trusted Pandas functions. The LLM never runs code."""
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field

from .data import Shop

MONTHS = ["January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December"]


class Plan(BaseModel):
    operation: Literal["total", "average", "count", "top", "bottom",
                       "trend", "unusual", "summary", "unsupported"]
    group: str | None = None
    value: str | None = None
    n: int = Field(1, ge=1, le=20)
    year: int | None = Field(None, ge=1900, le=2100)
    month: int | None = Field(None, ge=1, le=12)
    filters: dict[str, str] = Field(default_factory=dict)


class PlanError(ValueError):
    """A message that is safe to show to the user."""


def check(plan: Plan, shop: Shop) -> Plan:
    df = shop.df
    if plan.operation == "unsupported":
        raise PlanError("I can't answer that yet. Try asking about totals, best sellers, "
                        "monthly trends or unusual orders. For changes and forecasts, "
                        "open the Insights tab.")
    if plan.group and plan.group not in shop.groups:
        raise PlanError(f"Your file has no '{plan.group}' column to group by.")
    if plan.value and (plan.value not in df or not pd.api.types.is_numeric_dtype(df[plan.value])):
        raise PlanError(f"Your file has no number column called '{plan.value}'.")
    if plan.operation != "count" and not plan.value:
        plan.value = shop.money or shop.units
        if not plan.value:
            raise PlanError("I couldn't find a sales or quantity column in this file.")
    if plan.operation in ("top", "bottom") and not plan.group:
        raise PlanError("Which should I compare: " + " or ".join(shop.groups) + "?")
    if (plan.year or plan.month or plan.operation == "trend") and not shop.date:
        raise PlanError("This file has no date column, so I can't look at time.")
    for col, wanted in plan.filters.items():
        if col not in df or not (df[col].astype(str).str.lower() == wanted.lower()).any():
            raise PlanError(f"I couldn't find '{wanted}' in your file.")
    return plan


def rows_for(plan: Plan, shop: Shop) -> pd.DataFrame:
    df = shop.df
    if plan.year:
        df = df[df[shop.date].dt.year == plan.year]
    if plan.month:
        df = df[df[shop.date].dt.month == plan.month]
    for col, wanted in plan.filters.items():
        df = df[df[col].astype(str).str.lower() == wanted.lower()]
    if df.empty:
        raise PlanError("There are no sales for that time or place in your file.")
    return df


def money(x: float) -> str:
    return f"{x:,.0f}" if abs(x) >= 100 else f"{x:,.2f}".rstrip("0").rstrip(".")


def scope(plan: Plan) -> str:
    parts = list(plan.filters.values())
    if plan.month:
        parts.append(MONTHS[plan.month - 1])
    if plan.year:
        parts.append(str(plan.year))
    return f" ({', '.join(parts)})" if parts else ""


def run(plan: Plan, shop: Shop) -> dict:
    """Returns {title, answer, chart, points, table}."""
    plan = check(plan, shop)
    df = rows_for(plan, shop)
    value, where = plan.value, scope(plan)
    out = {"title": "", "answer": "", "chart": None, "points": [], "table": None}
    op = plan.operation

    if op == "summary":
        out["title"] = f"Overview{where}"
        line = f"{len(df):,} records"
        if shop.money:
            line += f", {money(df[shop.money].sum())} total {shop.money}"
        if shop.units:
            line += f", {money(df[shop.units].sum())} total {shop.units}"
        out["answer"] = line + "."
    elif op == "unusual":
        q1, q3 = df[value].quantile([0.25, 0.75])
        limit = q3 + 3 * (q3 - q1)
        odd = df[df[value] > limit].sort_values(value, ascending=False)
        out["title"] = f"Unusually large {value}{where}"
        out["answer"] = (f"{len(odd)} records are far above normal (more than {money(limit)}). "
                         "Check that these are real orders and not typing mistakes."
                         if len(odd) else "Nothing looks unusual.")
        if len(odd):
            table = odd.head(20).copy()
            if shop.date:
                table[shop.date] = table[shop.date].dt.strftime("%d %b %Y")
            out["table"] = table
    elif op == "trend":
        series = df.dropna(subset=[shop.date]).set_index(shop.date)[value].resample("MS").sum()
        out["points"] = [(d.strftime("%b %y"), float(v)) for d, v in series.items()]
        out["chart"] = "line"
        best = series.idxmax()
        out["title"] = f"Monthly {value}{where}"
        out["answer"] = f"Your best month was {best:%B %Y} with {money(series.max())}."
    elif plan.group:
        grouped = df.groupby(plan.group)[value] if value else df.groupby(plan.group)
        series = (grouped.size() if op == "count"
                  else grouped.mean() if op == "average" else grouped.sum())
        series = series.sort_values(ascending=op == "bottom")
        shown = series.head(max(plan.n, 8))
        out["points"] = [(str(k), float(v)) for k, v in shown.items()]
        out["chart"] = "bars"
        what = "number of sales" if op == "count" else value
        if op in ("top", "bottom"):
            rank = "Highest" if op == "top" else "Lowest"
            out["title"] = f"{rank} {what} by {plan.group}{where}"
            if plan.n == 1:
                out["answer"] = (f"{series.index[0]} has the {rank.lower()} {what}: "
                                 f"{money(series.iloc[0])}.")
            else:
                names = ", ".join(f"{k} ({money(v)})" for k, v in series.head(plan.n).items())
                out["answer"] = f"{rank} {min(plan.n, len(series))}: {names}."
        else:
            label = {"total": "Total", "average": "Average", "count": "Count of"}[op]
            out["title"] = f"{label} {value or 'sales'} by {plan.group}{where}"
            out["answer"] = f"{series.index[0]} leads with {money(series.iloc[0])}."
    else:
        if op == "count":
            out["title"], result = f"Number of sales{where}", len(df)
        elif op == "average":
            out["title"], result = f"Average {value} per record{where}", df[value].mean()
        else:
            out["title"], result = f"Total {value}{where}", df[value].sum()
        out["answer"] = f"{money(result)}"
    return out


def insights(shop: Shop) -> list[tuple[str, str]]:
    """Short facts shown as soon as a file is loaded."""
    df, found = shop.df, []
    value = shop.money or shop.units
    if not value:
        return found
    found.append((f"Total {value}", money(df[value].sum())))
    for group in shop.groups[:2]:
        found.append((f"Best {group}", str(df.groupby(group)[value].sum().idxmax())))
    if shop.date and df[shop.date].notna().any():
        monthly = df.dropna(subset=[shop.date]).set_index(shop.date)[value].resample("MS").sum()
        if len(monthly) > 1 and monthly.iloc[-2]:
            change = (monthly.iloc[-1] / monthly.iloc[-2] - 1) * 100
            found.append((f"{monthly.index[-1]:%B} vs {monthly.index[-2]:%B}", f"{change:+.0f}%"))
    return found
