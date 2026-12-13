from html import escape
from pathlib import Path

import streamlit as st

import insights_view

from analyst import charts, report
from analyst.data import prepare, read_csv
from analyst.engine import PlanError, insights, run
from analyst.planner import make_plan

ROOT = Path(__file__).parent
st.set_page_config(page_title="Dukaan Analyst", page_icon=":bar_chart:")
st.html(f"<style>{(ROOT / 'style.css').read_text()}</style>")
state = st.session_state
state.setdefault("history", [])


def load(source, name):
    try:
        shop = prepare(read_csv(source))
    except Exception:
        st.error("That file couldn't be opened. Save it as CSV and try again.")
        return
    if shop.df.empty or not (shop.money or shop.units):
        st.error("The file needs rows and at least one number column, such as sales.")
        return
    state.shop, state.name, state.history, state.error = shop, name, [], None


def ask(question):
    state.error = None
    try:
        with st.spinner("Looking through your sales..."):
            plan, engine = make_plan(question, state.shop)
            result = run(plan, state.shop)
    except PlanError as error:
        state.error = str(error)
        return
    result.update(question=question, plan=plan.model_dump(exclude_defaults=True), engine=engine)
    state.history.insert(0, result)


st.html('<div class="hero"><div><h1>Ask your shop&#8217;s sales anything</h1>'
        '<p>Type in English or Roman Urdu. No formulas needed.</p></div>'
        '<div class="pulse" aria-hidden="true"><i></i><i></i><i></i><i></i><i></i></div></div>')

if "shop" not in state:
    upload = st.file_uploader("Add your sales file (CSV)", type="csv")
    if upload:
        load(upload, upload.name)
        if "shop" in state:
            st.rerun()
    st.write("No file yet?")
    if st.button("Try it with sample shop data", type="primary"):
        load(ROOT / "data" / "sample_sales.csv", "Sample shop")
        st.rerun()
    st.stop()

shop = state.shop
left, right = st.columns([4, 1], vertical_alignment="center")
left.write(f"**{state.name}**: {len(shop.df):,} records")
if right.button("Change file", width="stretch"):
    del state["shop"]
    st.rerun()

facts = insights(shop)
st.html('<div class="facts">' + "".join(
    f'<div class="fact"><span>{escape(k)}</span><b>{escape(v)}</b></div>' for k, v in facts)
    + "</div>")

ask_tab, insight_tab = st.tabs(["Ask a question", "Insights"])
with ask_tab:
    with st.form("ask", clear_on_submit=True, border=False):
        box, send = st.columns([4, 1], vertical_alignment="bottom")
        question = box.text_input("Your question", placeholder="sab se zyada sale kis city mein hui?")
        if send.form_submit_button("Ask", type="primary", width="stretch") and question.strip():
            ask(question)

    group = shop.groups[0] if shop.groups else None
    suggestions = []
    if group:
        plural = group[:-1] + "ies" if group.endswith("y") else group + "s"
        suggestions.append(f"Top 3 {plural} by {shop.money or shop.units}")
    if shop.date:
        suggestions.append("Show the monthly trend")
    suggestions.append("Any unusual orders?")
    if len(shop.groups) > 1:
        suggestions.append(f"Sab se kam sale kis {shop.groups[1]} mein hui?")
    columns = st.columns(2)
    for i, text in enumerate(suggestions):
        if columns[i % 2].button(text, key=f"s{i}", width="stretch"):
            ask(text)

    if state.get("error"):
        st.warning(state.error)

    if state.history:
        latest = state.history[0]
        st.html(f'<p class="answer-title">{escape(latest["title"])}</p>'
                f'<div class="answer">{escape(latest["answer"])}</div>')
        if latest["chart"] == "bars":
            st.html(charts.bars(latest["points"]))
        elif latest["chart"] == "line":
            st.html(charts.line(latest["points"]))
        if latest["table"] is not None:
            st.dataframe(latest["table"], hide_index=True, width="stretch")
        with st.expander("How this was worked out"):
            st.write(f"Your question was read by: {latest['engine']}. "
                     "The numbers were calculated directly from your file.")
            st.json(latest["plan"])
        st.download_button("Download report (PDF)", report.build(facts, state.history[::-1]),
                           "shop-report.pdf", "application/pdf")

with insight_tab:
    insights_view.show(shop)
