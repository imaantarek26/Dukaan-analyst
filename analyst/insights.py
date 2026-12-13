"""What changed between two months, and a tested short-term forecast."""
import numpy as np
import pandas as pd

from .data import Shop


def complete_months(shop: Shop) -> pd.DataFrame:
    """Rows from finished months only, with a 'month' column."""
    df = shop.df.dropna(subset=[shop.date]).copy()
    df["month"] = df[shop.date].dt.to_period("M")
    last = df[shop.date].max()
    if not df.empty and last.day < last.days_in_month:
        df = df[df.month < last.to_period("M")]
    return df


def compare(shop: Shop, before: pd.Period, after: pd.Period) -> dict:
    """Splits a change into number of orders, order size and each product or city."""
    value = shop.money or shop.units
    df = complete_months(shop)
    a, b = df[df.month == before], df[df.month == after]
    total_a, total_b = a[value].sum(), b[value].sum()
    size_a = a[value].mean() if len(a) else 0.0
    size_b = b[value].mean() if len(b) else 0.0
    from_count = (len(b) - len(a)) * size_a
    groups = {}
    for group in shop.groups[:3]:
        diff = b.groupby(group)[value].sum().sub(a.groupby(group)[value].sum(), fill_value=0)
        diff = diff[diff != 0].sort_values(key=abs, ascending=False).head(5)
        groups[group] = [(str(k), float(v)) for k, v in diff.items()]
    q1, q3 = df[value].quantile([0.25, 0.75])
    limit = q3 + 3 * (q3 - q1)
    return {
        "value": value, "before": float(total_a), "after": float(total_b),
        "change": float(total_b - total_a),
        "percent": float((total_b / total_a - 1) * 100) if total_a else None,
        "orders": (len(a), len(b)),
        # these two always add up to the total change
        "from_count": float(from_count),
        "from_size": float(total_b - total_a - from_count),
        "from_unusual": float(b[value][b[value] > limit].sum() - a[value][a[value] > limit].sum()),
        "groups": groups,
    }


def recent_average(history, steps):
    return [float(np.mean(history[-3:]))] * steps


def last_month(history, steps):
    return [float(history[-1])] * steps


def straight_trend(history, steps):
    y = history[-12:]
    slope, start = np.polyfit(np.arange(len(y)), y, 1)
    return [max(0.0, float(start + slope * (len(y) + i))) for i in range(steps)]


def same_month_last_year(history, steps):
    return [float(history[-12 + i]) for i in range(steps)]


METHODS = {"average of the last 3 months": recent_average, "last month repeated": last_month,
           "straight-line trend": straight_trend, "same month last year": same_month_last_year}
STEPS, MIN_MONTHS, TESTS = 3, 9, 6


def forecast(shop: Shop) -> dict | None:
    """Picks the method with the smallest error when replayed on past months."""
    value = shop.money or shop.units
    df = complete_months(shop)
    if df.empty:
        return None
    series = df.groupby("month")[value].sum()
    series = series.reindex(pd.period_range(series.index[0], series.index[-1]), fill_value=0)
    y = series.to_numpy(dtype=float)
    if len(y) < MIN_MONTHS:
        return None
    starts = range(max(3, len(y) - TESTS - STEPS + 1), len(y) - STEPS + 1)
    scores = {}
    for name, method in METHODS.items():
        if name == "same month last year" and starts[0] < 12:
            continue  # not enough history to test it fairly
        errors = np.array([np.abs(np.array(method(y[:i], STEPS)) - y[i:i + STEPS])
                           for i in starts])
        actual = np.array([y[i:i + STEPS] for i in starts])
        scores[name] = (errors.sum() / max(actual.sum(), 1), errors)
    best = min(scores, key=lambda n: scores[n][0])
    error, errors = scores[best]
    predicted = METHODS[best](y, STEPS)
    spread = np.quantile(errors, 0.8, axis=0)
    return {
        "method": best, "error": float(error * 100), "months": len(y),
        "history": [(m.strftime("%b %y"), float(v)) for m, v in series.items()],
        "future": [((series.index[-1] + i + 1).strftime("%b %Y"), p,
                    max(0.0, p - float(s)), p + float(s))
                   for i, (p, s) in enumerate(zip(predicted, spread))],
        "scores": {n: float(s[0] * 100) for n, s in scores.items()},
    }
