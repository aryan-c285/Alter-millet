"""Test the millet swap program. Run this file.

1. Runs automatic checks and prints PASS or FAIL.
2. Writes test_results.csv: every recipe with every disease, for you to review in Excel.
"""
import csv, sys
import millet_swap as ms

recipes, millets, rules = ms.load_all()
ready, _ = ms.ready_recipes(recipes, millets, rules)
failed = 0


def check(name, passed, detail=""):
    global failed
    failed += not passed
    print(f"{'PASS' if passed else 'FAIL'}  {name}{'  (' + detail + ')' if detail else ''}")


def total(ingredients, dish="roti", name="Test"):
    items = [{"name": n, "phrase": f"{a or ''} {u or ''} {n}", "amount": a, "unit": u, "minor": False} for n, a, u in ingredients]
    return ms.calculate({"name": name, "ingredients": items}, dish)


base = [("rice", 100, "g"), ("sugar", 20, "g"), ("oil", 5, "g"), ("salt", 2, "g")]
plain = total(base)

print("AUTOMATIC CHECKS")
check("All recipes and rules load", len(recipes) > 0 and len(millets) > 0 and len(rules) == 10,
      f"{len(recipes)} recipes, {len(millets)} millet recipes, {len(rules)} diseases")
check("A recipe compared with itself scores 0", all(ms.score(plain, plain, r)[0] == 0 for r in rules.values()))
double = total([(n, a * 2, u) for n, a, u in base])
check("Doubling a recipe does not change its score", all(ms.score(plain, double, r)[0] == 0 for r in rules.values()))
sweet = total(base + [("sugar", 50, "g")])
check("More sugar lowers the diabetes score", ms.score(plain, sweet, rules["Type 2 Diabetes"])[0] < 0)
check("More sugar lowers the dental caries score", ms.score(plain, sweet, rules["Dental Caries"])[0] < 0)
fatty = total(base + [("ghee", 30, "g")])
check("More ghee lowers the cholesterol score", ms.score(plain, fatty, rules["Cholesterol"])[0] < 0)
salty = total(base + [("salt", 5, "g")])
check("More salt lowers the hypertension score", ms.score(plain, salty, rules["Hypertension"])[0] < 0)
ragi = total([("ragi flour", 100, "g"), *base[1:]])
check("Swapping rice for ragi raises the osteoporosis score", ms.score(plain, ragi, rules["Osteoporosis"])[0] > 0)
no_salt = total(base[:3])
check("Sodium is skipped when salt is missing", "Sodium" in ms.score(plain, no_salt, rules["CKD"])[2])
kheer = next((r for r in recipes if "M65" in r["millet_options"] and ms.usable(r)[0]), None)
if kheer:
    skipped = lambda d: "M65" in [s["id"] for s, _ in ms.find_swaps(kheer, rules[d], millets)[2]]
    check("A sweet with no sugar listed is skipped for diabetes only", skipped("Type 2 Diabetes") and not skipped("Osteoporosis"))
samosa = [r for r in ready if ms.kind(r["name"]) == "samosa"]
if samosa:
    order = [ms.kind(s["recipe"]["name"]) for s in ms.find_swaps(samosa[0], rules["Cholesterol"], millets)[1]]
    check("Samosa is matched with millet samosa before kachori", order[0] == "samosa" and "kachori" not in order[:order.count("samosa")])
check("Meat recipes are never offered a vegetarian swap", not any(ms.find_swaps(r, rules["Cholesterol"], millets)[1] for r in recipes if ms.meat_in(r)))
check("No recipe in the list contains meat or fish", not any(ms.meat_in(r) for r in ready))
check("An unknown main ingredient is rejected", bool(total([("rice", 50, "g"), ("xyz berry", 50, "g")])["problems"]))
scores = [s["score"] for r in ready for rule in rules.values() for s in ms.find_swaps(r, rule, millets)[1]]
check("Every score is between -100 and +100", all(-100 <= s <= 100 for s in scores), f"{len(scores)} scores")
checked = [q for r in recipes for c in [ms.calculate(r, r["dish"])] if not c["problems"] for q in [ms.quality(r, c)] if q]
close = sum(0.75 <= q <= 1.25 for q in checked)
check("At least 75% of recipes are within 25% of their own calories", bool(checked) and close / len(checked) >= 0.75, f"{close} of {len(checked)}")

check("Every recipe shown has grain, flour or dal to replace", all(ms.grain_weight(r) >= ms.MIN_GRAIN for r in ready))
check("Only the same dish is suggested", all(ms.kind(s["recipe"]["name"]) == ms.kind(r["name"]) for r in ready for rule in rules.values() for s in ms.find_swaps(r, rule, millets)[1]))

same = all(sorted((s["recipe"]["id"], s["score"]) for s in ms.recommended(ms.find_swaps_multi(r, {d: rule}, millets)[1]))
           == sorted((s["recipe"]["id"], s["score"]) for s in ms.find_swaps(r, rule, millets)[1] if s["score"] >= ms.MIN_SCORE)
           for r in ready[:60] for d, rule in rules.items()
           if not (ms.calculate(r, r["dish"])["sugar_unknown"] and ms.uses_sugar(rule)))
check("One condition gives the same swaps through the multi-condition code", same)
three = {d: rules[d] for d in ("Type 2 Diabetes", "Hypertension", "CKD")}
multi = [s for r in ready[:60] for s in ms.recommended(ms.find_swaps_multi(r, three, millets)[1])]
check("With several conditions, swaps are not worse for any of them", multi and all(s["worst"] >= ms.MIN_EACH and s["score"] >= ms.MIN_SCORE for s in multi))
check("CKD and osteoporosis conflict on protein", list(ms.conflicts({d: rules[d] for d in ("CKD", "Osteoporosis")})) == ["protein_g"])

path = ms.HERE / "test_results.csv"
try:
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        out = csv.writer(f)
        out.writerow(["Original recipe", "Disease", "Best millet swap", "Score", "Other millet swaps", "What changed (per 100 kcal, calories per 100 g)",
                      "Still high in", "Notes", "Original's calories checked"])
        for r in sorted(ready, key=lambda r: (r["dish"], r["name"])):
            for disease, rule in rules.items():
                original, results, _ = ms.find_swaps(r, rule, millets)
                blocked = original["sugar_unknown"] and ms.uses_sugar(rule)
                good = [] if blocked else [s for s in results if s["score"] >= ms.MIN_SCORE]
                best = good[0] if good else None
                out.writerow([r["name"], disease, best["recipe"]["name"] if best else "Cannot compare: no sugar amount" if blocked else "No suitable swap",
                              best["score"] if best else "", "; ".join(f"{s['recipe']['name']} ({s['score']:+d})" for s in good[1:3]),
                              "; ".join(f"{ms.LABEL[n]} {old:.1f} to {new:.1f}" for n, old, new, _ in best["details"]) if best else "",
                              ", ".join(best["high"]) if best else "", "; ".join(best["notes"]) if best else "",
                              "yes" if r.get("expected_total_kcal") else "no"])
    print(f"\n{'All checks passed.' if not failed else f'{failed} check(s) FAILED. Send me this output.'}")
    print(f"Review file: {path}")
except PermissionError:
    sys.exit("Close test_results.csv in Excel, then run this again.")
