"""Creates data/sample_sales.csv (made-up data, fixed seed)."""
import csv, random
from datetime import date, timedelta

random.seed(7)
PRODUCTS = {"Rice 5kg": 1900, "Cooking Oil": 2600, "Sugar 1kg": 160, "Tea Pack": 850,
            "Flour 10kg": 1350, "Milk Carton": 290, "Soap": 120, "Biscuits": 60}
CITIES = {"Rawalpindi": 4, "Islamabad": 3, "Lahore": 2, "Peshawar": 1}
rows = []
day = date(2025, 1, 1)
while day <= date(2026, 11, 30):
    for _ in range(random.randint(1, 4)):
        product = random.choice(list(PRODUCTS))
        qty = random.randint(1, 12)
        if random.random() < 0.006:
            qty *= 20  # a few unusual bulk orders
        city = random.choices(list(CITIES), weights=CITIES.values())[0]
        rows.append([day.isoformat(), product, city, qty, qty * PRODUCTS[product]])
    day += timedelta(days=1)
with open("data/sample_sales.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["date", "product", "city", "quantity", "sales"])
    w.writerows(rows)
