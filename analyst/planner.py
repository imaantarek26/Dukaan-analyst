"""Turns a question into a Plan, using Ollama if it is running, otherwise keyword rules."""
import json
import os
import re

import requests

from .data import Shop
from .engine import MONTHS, Plan, PlanError, check

OLLAMA = os.getenv("OLLAMA_URL", "http://localhost:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen2.5:3b")

SYNONYMS = {"product": ["product", "item", "cheez", "saman"],
            "city": ["city", "cities", "shehar", "sheher", "shahar"],
            "region": ["region", "area", "ilaqa"],
            "category": ["category", "type", "qisam"]}


def has(text: str, *words: str) -> bool:
    return any(re.search(rf"\b{w}\b", text) for w in words)


def rule_plan(question: str, shop: Shop) -> Plan:
    q = question.lower().strip()
    plan = Plan(operation="unsupported")

    for col in shop.groups:
        low = col.lower()
        names = {low, low + "s", low[:-1] + "ies" if low.endswith("y") else low}
        for key, words in SYNONYMS.items():
            if key in col.lower():
                names |= set(words) | {w + "s" for w in words}
        if plan.group is None and has(q, *map(re.escape, names)):
            plan.group = col
        for item in shop.df[col].dropna().astype(str).unique():
            if re.search(rf"(?<!\w){re.escape(item.lower())}(?!\w)", q):
                plan.filters[col] = item
    if plan.group in plan.filters:
        plan.group = None

    year = re.search(r"\b(19|20)\d\d\b", q)
    if year:
        plan.year = int(year.group())
    for i, name in enumerate(MONTHS, 1):
        if has(q, name.lower()) or (name != "May" and has(q, name[:3].lower())):
            plan.month = i
    count = re.search(r"\b(?:top|best|worst|bottom)\s+(\d{1,2})\b", q)
    if count:
        plan.n = max(1, min(20, int(count.group(1))))

    if shop.units and has(q, "quantity", "units", "qty", "pieces", "adad", shop.units.lower()):
        plan.value = shop.units
    elif shop.money and has(q, "sales?", "revenue", "amount", "paisa", "paise", "raqam", "kamai",
                            re.escape(shop.money.lower())):
        plan.value = shop.money

    if has(q, "unusual", "strange", "odd", "anomal\\w*", "ajeeb", "outliers?"):
        plan.operation = "unusual"
    elif has(q, "trend", "monthly", "over time", "har mahine", "mahana", "month by month"):
        plan.operation = "trend"
    elif has(q, "average", "avg", "mean", "ausat", "aust"):
        plan.operation = "average"
    elif has(q, "how many", "count", "kitni baar", "number of (?:sales|orders)"):
        plan.operation = "count"
    elif has(q, "lowest", "least", "worst", "bottom", "sab ?se kam"):
        plan.operation = "bottom"
    elif has(q, "top", "highest", "most", "best", "sab ?se (?:zyada|ziada|zada)"):
        plan.operation = "top"
    elif has(q, "summary", "summari[sz]e", "overview", "khulasa"):
        plan.operation = "summary"
    elif has(q, "total", "sum", "kul", "kitni", "kitna", "how much") or plan.group or plan.filters:
        plan.operation = "total"

    if has(q, "why", "will", "predict\\w*", "forecast\\w*", "next (?:week|month|year)"):
        plan.operation = "unsupported"
    if plan.operation in ("top", "bottom") and not plan.group:
        if has(q, "month", "mahina", "mahine") or has(q, "day", "din"):
            plan.operation = "unsupported"
        elif has(q, "sell\\w*", "bik\\w*"):
            plan.group = next((c for c in shop.groups if "product" in c.lower()), None)
    return plan


def parse_reply(text: str) -> Plan:
    return Plan.model_validate(json.loads(text))


def llm_plan(question: str, shop: Shop) -> Plan:
    columns = {g: shop.df[g].dropna().astype(str).unique()[:30].tolist() for g in shop.groups}
    numbers = [c for c in (shop.money, shop.units) if c]
    system = (
        "Turn a shop owner's question (English or Roman Urdu) into a JSON plan.\n"
        f"Group columns and example values: {json.dumps(columns)}\n"
        f"Number columns: {numbers}\n"
        "Use 'top'/'bottom' for best/worst, 'trend' for month by month, 'unusual' for odd "
        "orders. filters maps a column to one value. If the question cannot be answered "
        "from these columns, use 'unsupported'. Never invent columns."
    )
    messages = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    for attempt in range(2):
        reply = requests.post(f"{OLLAMA}/api/chat", timeout=90, json={
            "model": MODEL, "messages": messages, "stream": False,
            "format": Plan.model_json_schema(), "options": {"temperature": 0},
        })
        reply.raise_for_status()
        content = reply.json()["message"]["content"]
        try:
            return check(parse_reply(content), shop)
        except ValueError as error:  # bad JSON, bad schema or bad column
            if attempt:
                raise PlanError(str(error) if isinstance(error, PlanError)
                                else "I didn't understand that. Please ask it another way.")
            messages += [{"role": "assistant", "content": content},
                         {"role": "user", "content": f"That plan was invalid: {error}. Fix it."}]


def make_plan(question: str, shop: Shop, use_llm: bool = True) -> tuple[Plan, str]:
    if use_llm:
        try:
            return llm_plan(question, shop), MODEL
        except requests.RequestException:
            pass
    return rule_plan(question, shop), "built-in rules"
