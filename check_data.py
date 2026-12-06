import json

with open("loan_data.json", encoding="utf-8") as f:
    data = json.load(f)

banks = data["banks"]
print(f"Total entries: {len(banks)}\n")

for b in banks:
    missing = [k for k in ("rate_min", "rate_max", "max_tenure_years") if b.get(k) is None]
    flag = f"   <-- missing: {', '.join(missing)}" if missing else ""
    print(f"{b['name']:<14} {b['loan_type']:<24} {b['rate_min']} - {b['rate_max']}{flag}")