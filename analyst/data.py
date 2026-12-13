"""Loading a shop file and working out which column means what."""
from dataclasses import dataclass, field

import pandas as pd

HINTS = {
    "money": ["sales", "amount", "revenue", "total", "price", "value", "raqam"],
    "units": ["quantity", "qty", "units", "pieces"],
}


@dataclass
class Shop:
    df: pd.DataFrame
    date: str | None = None
    money: str | None = None
    units: str | None = None
    groups: list[str] = field(default_factory=list)


def read_csv(source) -> pd.DataFrame:
    try:
        df = pd.read_csv(source)
    except UnicodeDecodeError:
        source.seek(0)
        df = pd.read_csv(source, encoding="latin-1")
    df.columns = [str(c).strip() for c in df.columns]
    return df


def prepare(df: pd.DataFrame) -> Shop:
    df = df.copy()
    shop = Shop(df)
    for col in df.columns:
        if "date" in col.lower() or col.lower() in ("day", "tareekh"):
            parsed = pd.to_datetime(df[col], errors="coerce", format="mixed")
            if parsed.notna().mean() > 0.8:
                df[col], shop.date = parsed, col
                break
    for col in df.columns:
        if col == shop.date or pd.api.types.is_numeric_dtype(df[col]):
            continue
        as_number = pd.to_numeric(df[col].astype(str).str.replace(",", ""), errors="coerce")
        if as_number.notna().mean() > 0.9:
            df[col] = as_number
    numbers = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]
    for role, words in HINTS.items():
        match = next((c for w in words for c in numbers
                      if w in c.lower() and c != shop.money), None)
        setattr(shop, role, match)
    if shop.money is None:
        shop.money = next((c for c in numbers
                           if c != shop.units and not c.lower().endswith("id")), None)
    shop.groups = [c for c in df.columns
                   if c not in numbers and c != shop.date and 1 < df[c].nunique() <= 200]
    return shop
