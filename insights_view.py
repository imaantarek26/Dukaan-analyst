from html import escape

import streamlit as st

from analyst import charts
from analyst.engine import money
from analyst.insights import MIN_MONTHS, complete_months, compare, forecast


def signed(x):
    return ("+" if x > 0 else "-" if x < 0 else "") + money(abs(x))


def what_changed(shop):
    st.subheader("What changed")
    months = sorted(complete_months(shop).month.unique())
    if len(months) < 2:
        st.info("This needs at least two finished months of sales.")
        return
    label = lambda m: m.strftime("%B %Y")
    left, right = st.columns(2)
    after = right.selectbox("Month", months, index=len(months) - 1, format_func=label)
    before = left.selectbox("Compared with", months, index=len(months) - 2, format_func=label)
    if before == after:
        st.info("Pick two different months.")
        return
    r = compare(shop, before, after)
    word = "rose" if r["change"] > 0 else "fell" if r["change"] < 0 else "did not change"
    percent = f" ({r['percent']:+.0f}%)" if r["percent"] else ""
    amount = f" by {money(abs(r['change']))}" if r["change"] else ""
    st.html(f'<div class="answer">{escape(r["value"].capitalize())} {word}{amount}{percent} '
            f'in {label(after)}, compared with {label(before)}.</div>')
    st.write(f"Orders went from {r['orders'][0]} to {r['orders'][1]}. "
             f"Effect of the number of orders: **{signed(r['from_count'])}**. "
             f"Effect of order size: **{signed(r['from_size'])}**.")
    if r["from_unusual"]:
        st.write("Without unusually large orders in both months, the change would be "
                 f"**{signed(r['change'] - r['from_unusual'])}**.")
    for group, items in r["groups"].items():
        if items:
            st.write(f"Biggest changes by {group}")
            st.html(charts.changes(items))
    st.caption("This shows where sales changed. Your file can't tell why customers bought "
               "more or less, such as prices, holidays or a new competitor.")


def looking_ahead(shop):
    st.subheader("Next 3 months")
    result = forecast(shop)
    if not result:
        st.info(f"A forecast needs at least {MIN_MONTHS} finished months of sales.")
        return
    total = sum(f[1] for f in result["future"])
    st.html(f'<div class="answer">About {money(total)} over the next 3 months.</div>')
    st.html(charts.forecast_line(result["history"], result["future"]))
    st.dataframe(
        [{"Month": m, "Estimate": money(p), "Likely between": f"{money(lo)} and {money(hi)}"}
         for m, p, lo, hi in result["future"]], hide_index=True, width="stretch")
    st.write(f"When tried on past months, this estimate was off by about "
             f"**{result['error']:.0f}%** on average.")
    if result["months"] < 24:
        st.warning("There are less than two years of sales here, so treat this as a rough "
                   "guide. It can't learn yearly patterns such as Eid or winter yet.")
    with st.expander("How the forecast was chosen"):
        st.write(f"Method used: {result['method']}. Error of each method on past months:")
        for name, error in sorted(result["scores"].items(), key=lambda s: s[1]):
            st.write(f"- {name}: {error:.1f}%")


def show(shop):
    if not shop.date:
        st.info("Insights need a date column in your file.")
        return
    what_changed(shop)
    looking_ahead(shop)
