"""Find the best millet swap for a recipe and a disease.

Run this file, pick a recipe, then pick a disease.
It needs these files in the same folder:
  kept_recipes.json    original recipes (made by filter_recipes.py)
  millet_recipes.json  our millet recipes
  foods.csv            nutrition per 100 g of each food
  disease_rules.csv    which nutrients should be higher or lower

This is a student project. It is not medical advice.
"""
import csv, json, re, sys
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
NUTRIENTS = ["kcal", "protein_g", "carbs_g", "fibre_g", "saturated_fat_g", "added_sugar_g",
             "sodium_mg", "potassium_mg", "calcium_mg", "magnesium_mg", "phosphorus_mg"]
LABEL = {"kcal": "Calories", "protein_g": "Protein", "carbs_g": "Carbs", "fibre_g": "Fibre",
         "saturated_fat_g": "Saturated fat", "added_sugar_g": "Added sugar", "sodium_mg": "Sodium",
         "potassium_mg": "Potassium", "calcium_mg": "Calcium", "magnesium_mg": "Magnesium",
         "phosphorus_mg": "Phosphorus"}
# US FDA daily value for 2,000 kcal, shown here per 100 kcal. A change is measured against at least
# this much, so a tiny difference (such as 0.1 g against 0.2 g) cannot decide the score.
BASE = {"kcal": 100, "protein_g": 2.5, "carbs_g": 13.75, "fibre_g": 1.4, "saturated_fat_g": 1.0,
        "added_sugar_g": 2.5, "sodium_mg": 115, "potassium_mg": 235, "calcium_mg": 65,
        "magnesium_mg": 21, "phosphorus_mg": 62.5}
# Grams in one cup of each form of millet or pulse
FORMS = [(r"flour|besan", 120), (r"rawa|rava|semolina", 165), (r"flake|puff", 45), (r"vermicelli", 200), (r"", 200)]
# What kind of dish a name describes. First match wins, so specific names come before general ones.
KINDS = [(re.compile(p, re.I), k) for p, k in [
    (r"muffin di verdura|bolo levedo", "bread roll"), (r"mousse cake", "mousse cake"), (r"kulfi cake", "kulfi cake"),
    (r"brownie biscotti", "biscotti"), (r"kozhakattai", "kozhakattai"), (r"ribbon pako", "ribbon pakoda"),
    (r"potato pancake", "potato pancake"), (r"(mandarin|chinese) pancake", "chinese pancake"),
    (r"lemon (rice|millet)", "lemon rice"), (r"mexican rice", "mexican rice"), (r"cheese sticks", "cheese sticks"),
    (r"pin ?wheel", "pinwheel"), (r"kachori", "kachori"), (r"samosa", "samosa"),
    (r"sweet\W* pongal|pongal \(sweet|shakk?ara|chakkara", "sweet pongal"), (r"kheer|payasam|phirni|rice pudding", "kheer"),
    (r"mysore pak", "mysore pak"), (r"\bpeda", "peda"), (r"b[au]rfi", "barfi"), (r"churma", "churma"), (r"kesari|sheera", "kesari"),
    (r"hal[wv]a", "halwa"), (r"kulfi", "kulfi"), (r"ice cream", "ice cream"), (r"\blassi\b", "lassi"), (r"milk ?shake", "milkshake"),
    (r"badam milk", "badam milk"), (r"bhajj", "bhajji"), (r"pako[dr]|pokk?awada", "pakora"), (r"uggani", "uggani"), (r"upma", "upma"), (r"bis[ie]", "bisi bele bath"), (r"pongal", "pongal"),
    (r"khich", "khichdi"), (r"gulab|kala ?jam", "gulab jamun"), (r"dora cake", "dora cake"), 
    (r"paniyaram", "paniyaram"), (r"\bappe\b", "appe"),
    (r"idl[iy]", "idli"), (r"pesarattu", "pesarattu"), (r"adai", "adai"), (r"uttapam", "uttapam"), (r"dosa", "dosa"),
    (r"thalipeeth", "thalipeeth"), (r"thepla", "thepla"), (r"paratha", "paratha"), (r"tortilla", "tortilla"), (r"roti|chapati", "roti"),
    (r"cr[eê]pe", "crepe"), (r"pancake", "pancake"),
    (r"pula[ov]|pilaf", "pulao"), (r"biryani", "biryani"), (r"cutlet", "cutlet"), (r"tikki", "tikki"), (r"patties", "patties"),
    (r"muruku|murukku|chakli", "muruku"), (r"\bsev\b", "sev"), (r"pani ?puri", "pani puri"), (r"bhel", "bhel"),
    (r"fried rice", "fried rice"), (r"coconut rice", "coconut rice"),
    (r"tomato rice", "tomato rice"), (r"(curd|yogurt) rice", "curd rice"), (r"mango rice", "mango rice"),
    (r"(mint|pudina) rice", "mint rice"), (r"coriander rice", "coriander rice"), (r"risotto", "risotto"),
    (r"manchurian", "manchurian"), (r"gobi", "gobi 65"), (r"onion rings", "onion rings"), (r"cheese balls", "cheese balls"),
    (r"jalebi", "jalebi"), (r"ras ?a?gul+a|ras ?malai", "rasgulla"), (r"cookie|biscuit|nankhatai", "cookie"), (r"pizza", "pizza"),
    (r"porridge|malt\b", "porridge"), (r"coffee", "cold coffee"), (r"smoothie", "smoothie"), (r"salad", "grain salad"),
    (r"la[d]+[ou]+", "ladoo"), (r"muffin", "muffin"), (r"brownie", "brownie"), (r"haleem", "haleem"), (r"fries", "french fries"),
    (r"mousse cake|pudding cake", "cake"), (r"pudding", "chocolate pudding"), (r"mousse", "mousse"), (r"cake", "cake")]]
MEAT = re.compile(r"\b(meat|lamb|mutton|beef|chicken|pork|bacon|ham|sausages?|keema|fish|prawns?|shrimps?|crab|lobster|mussels?|"
                  r"anchov\w+|goat(?! cheese)|turkey|duck|tuna|salmon|gelatin\w?|lard|crabmeat|steak|sirloin|hot dogs?|worcestershire|"
                  r"oysters?(?! mushroom)|salami|pepperoni|chorizo|spam|veal|venison|squid|clams?|scallops?|halibut|cod)\b", re.I)
EGG = re.compile(r"\beggs?\b(?! roll)", re.I)
UNITS = {"g": 1, "ml": 1, "kg": 1000, "kilogram": 1000, "l": 1000, "liter": 1000, "litre": 1000, "ounce": 28.35, "oz": 28.35,
         "fluid ounce": 30, "quart": 946, "pint": 473, "pound": 453.6, "lb": 453.6, "pinch": 0.3, "drop": 0.05,
         "slice": 28, "inch": 5, "string": 1, "spring": 1, "sprig": 1, "strand": 0.01, "thread": 0.01, "leaves": 0.3}
ABSORBED = 0.10        # frying oil absorbed, as a share of the food's weight (assumption)
UNKNOWN_FAT = 10       # grams of oil or ghee when a recipe gives no amount (assumption)
MIN_SCORE = 10         # smaller gains than this are too small to recommend
MAX_PER_DISH = 25      # show at most this many originals of one dish, most accurate first (0 = show all)
SHOW_SIMILAR = False   # True also shows similar dishes, such as a pinwheel for a samosa
MIN_GRAIN = 15         # the original needs this many grams of grain, flour or dal for a millet to replace
GRAINS = re.compile(r"^(barley|besan|bread flour|cornflour|cornmeal|dal,|egg roll wrapper|gluten flour|maida|masoor dal|matzo|moong dal|"
                    r"oats|phyllo|poha|quinoa|rice|rye flour|sago|semolina|soy flour|spelt|starch|toor dal|urad dal|vermicelli|"
                    r"wheat|white bread|bran cereal)", re.I)
SWEET = {"kheer", "barfi", "halwa", "ladoo", "gulab jamun", "ice cream", "muffin", "cake", "brownie", "jalebi", "balushahi",
         "rasgulla", "chikki", "chocolate pudding", "faluda"}
DRINKS = {"lassi or milkshake", "smoothie", "cold coffee"}
SWEETENERS = {"Sugar", "Powdered sugar", "Jaggery", "Honey", "Molasses", "Condensed milk", "Chocolate (dark)", "White chocolate", "Date", "Sweetened coconut",
              "Syrup", "Jam", "Milk chocolate", "Sugar substitute", "Marshmallow", "Toffee, caramel or butterscotch", "Cranberry, dried"}
FATS = {"Cooking oil", "Ghee", "Butter", "Sesame oil", "Olive oil", "Shortening", "Margarine"}
# Grams used when a recipe lists one of these small extras without an amount (assumption)
SMALL_EXTRAS = {"Cashew and mixed nuts": 10, "Almond": 10, "Sesame seed": 5, "Powdered sugar": 15, "Cornmeal": 10, "Spring onion": 15, "Pistachio": 10, "Peanut": 10, "Raisin": 10, "Coconut, dry": 10,
                "Coconut, fresh": 10, "Tutti frutti": 20, "Besan or chana dal": 5, "Urad dal": 5, "Milk": 30,
                "Onion": 50, "Tomato": 50, "Carrot": 50, "Potato": 50, "Peas": 30, "Capsicum": 30}
NEEDS_FAT = {"upma", "khichdi", "pulao", "biryani", "fried rice"}
# Upper limits per 100 kcal, from a 2,000 kcal day: WHO sugar limit of 10% of calories,
# saturated fat 10% of calories, and 2,300 mg sodium.
LIMIT = {"added_sugar_g": 2.5, "saturated_fat_g": 1.11, "sodium_mg": 115}
FRIED = {"samosa", "gulab jamun", "french fries", "muruku or sev", "pakora", "jalebi", "balushahi"}


def load_csv(name):
    with open(HERE / name, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_json(name):
    path = HERE / name
    if not path.is_file():
        sys.exit(f"Missing file: {name}. Put it in {HERE}")
    return json.loads(path.read_text(encoding="utf-8-sig"))


FOODS = load_csv("foods.csv")
for food in FOODS:
    food["re"] = re.compile(food["match"], re.I)
    for key in NUTRIENTS + ["grams_per_cup", "grams_per_piece"]:
        food[key] = float(food[key])


@lru_cache(maxsize=None)
def find_food(name, phrase):
    """Match the ingredient name first, then the full phrase."""
    if re.search(r"\bsweetened\b.*coconut|condensed|evaporated|powdered milk|dry milk|bengal gram|black lentil|par-?boiled",
                 phrase, re.I):
        name = phrase
    for text in (name or "", phrase):
        for food in FOODS:
            if text and food["re"].search(text):
                return food


def grams(item, food):
    amount, unit = item["amount"], (item["unit"] or "piece").lower().strip()
    if amount is None:
        return None
    cup = food["grams_per_cup"]
    if not cup:                                   # millets and besan depend on their form
        cup = next(g for pattern, g in FORMS if re.search(pattern, f"{item['name']} {item['phrase']}", re.I))
    phrase = item["phrase"].lower()
    if unit == "piece" and re.search(r"\bsquares?\b", phrase):
        weight = amount * 28                      # a baking chocolate square is 1 ounce
    elif unit == "piece" and re.search(r"\bsticks?\b", phrase) and food["food"] in FATS:
        weight = amount * 113                     # a US butter stick
    elif unit in ("ml", "milliliter", "milliliters"):
        weight = amount * cup / 240
    elif unit.startswith("cup"):
        weight = amount * cup
    elif unit in ("tbsp", "tablespoon", "tablespoons", "table spoon"):
        weight = amount * cup / 16
    elif unit in ("tsp", "teaspoon", "teaspoons"):
        weight = amount * cup / 48
    elif unit.startswith("bunch"):
        weight = amount * (100 if "onion" in phrase else 30)
    elif unit.startswith("can"):
        weight = amount * (850 if "mango" in phrase else 225 if "cream" in phrase else 397 if "condensed" in phrase else 354)
    elif unit in UNITS or unit.rstrip("s") in UNITS or unit == "pinches":
        weight = amount * UNITS.get(unit, UNITS.get(unit.rstrip("s"), UNITS["pinch"]))
    elif unit in ("piece", "packet", "package", "clove", "cloves", "pod", "pods"):
        weight = amount * food["grams_per_piece"]
        weight *= 1.4 if "large" in phrase else 0.65 if "small" in phrase else 1
    else:
        return None
    if food["food"].startswith(("Rice", "Moong", "Masoor")) and re.search(r"(?<!un)\bcooked\b", phrase):
        weight *= 0.32                            # cooked rice and dal are mostly water
    return weight


def calculate(recipe, dish):
    """Total nutrition of a recipe. Returns totals, weight, assumptions and problems."""
    total, weight, notes, problems = dict.fromkeys(NUTRIENTS, 0.0), 0.0, [], []
    fat_given = fat_missing = salt_given = sweet = sugar_unknown = hidden_salt = False
    baked = re.search(r"baked|air[- ]?fr|steamed", recipe["name"], re.I)
    deep_fried = dish in FRIED and not baked

    def add(food, g):
        for n in NUTRIENTS:
            total[n] += food[n] * g / 100

    estimated = []
    for item in recipe["ingredients"]:
        text = f"{item['name']} {item['phrase']}".lower()
        main = item.get("main", not item.get("minor"))
        food = find_food(item["name"], item["phrase"])
        is_fat = bool(food) and food["food"] in FATS
        if is_fat and (item.get("frying_oil") or re.search(r"fry", text)):
            deep_fried = True                     # counted at the end as absorbed oil
            continue
        # "Salt and oil as required" and similar: the oil is there but has no amount
        if re.search(r"\b(oil|ghee)\b", text) and (item["amount"] is None or not is_fat):
            fat_missing = True
            if is_fat or item["amount"] is None:
                continue
        if not food or food["source"] == "UNSUPPORTED":
            if main or food:
                problems.append(f"no nutrition data for {item['name']}")
            continue
        g = grams(item, food)
        hidden_salt |= food["food"] == "Sorghum idli mix"      # ready-made mix contains an unknown amount of salt
        if g is None and food["food"] in ("Sugar", "Jaggery") and main:
            sugar_unknown = True
            continue
        if g is None and main and food["food"] in SMALL_EXTRAS:
            g = SMALL_EXTRAS[food["food"]]
            estimated.append(food["food"].lower())
        if g is None:
            if food["source"].startswith("No nutrition") or food["food"] == "Salt" or not main:
                continue
            problems.append(f"no usable amount for {item['name']}")
            continue
        salt_given |= food["food"] == "Salt"
        sweet |= food["food"] in SWEETENERS
        if food["food"] == "Date":
            notes.append("the sugar in dates is counted as added sugar")
        fat_given |= is_fat
        add(food, g)
        if food["food"] != "Water":
            weight += g

    if deep_fried:
        add(next(f for f in FOODS if f["food"] == "Cooking oil"), weight * ABSORBED)
        weight *= 1 + ABSORBED
        notes.append("frying oil estimated at 10% of the food's weight")
    elif fat_missing or (dish in NEEDS_FAT and not fat_given):
        add(next(f for f in FOODS if f["food"] == "Cooking oil"), UNKNOWN_FAT)
        weight += UNKNOWN_FAT
        notes.append(f"oil amount not given, so {UNKNOWN_FAT} g was assumed")
    if estimated:
        notes.append("small amounts estimated for: " + ", ".join(dict.fromkeys(estimated)))
    if total["kcal"] < 20 or weight <= 0:
        problems.append("too few calories found")
    return {"total": total, "weight": weight, "notes": notes, "problems": problems,
            "salt_unknown": hidden_salt or (not salt_given and dish not in SWEET | DRINKS),
            "sugar_unknown": sugar_unknown or (dish in SWEET and not sweet)}


def comparable(calc):
    """Nutrients per 100 kcal. Calories are per 100 g of ingredients, without water."""
    out = {n: calc["total"][n] * 100 / calc["total"]["kcal"] for n in NUTRIENTS}
    out["kcal"] = calc["total"]["kcal"] * 100 / calc["weight"]
    return out


def score(original, swap, rules):
    """From -100 (much worse) to +100 (much better)."""
    old, new = comparable(original), comparable(swap)
    points = weights = 0
    details, skipped = [], []
    for rule in rules:
        n, weight = rule["nutrient"], float(rule["weight"])
        if n == "sodium_mg" and (original["salt_unknown"] or swap["salt_unknown"]):
            skipped.append(LABEL[n])
            continue
        change = (new[n] - old[n]) / max(new[n], old[n], BASE[n])
        good = change if rule["should_be"] == "higher" else -change
        points += weight * good
        weights += weight
        details.append((n, old[n], new[n], good))
    return (round(100 * points / weights) if weights else None), details, skipped


def still_high(calc, rules):
    """Nutrients this disease should limit that are still above the daily-limit level in the swap."""
    per_100_kcal, lower = comparable(calc), {r["nutrient"] for r in rules if r["should_be"] == "lower"}
    return [LABEL[n] for n, limit in LIMIT.items()
            if n in lower and per_100_kcal[n] > limit and not (n == "sodium_mg" and calc["salt_unknown"])]


def load_all():
    millets, rules = {r["id"]: r for r in load_json("millet_recipes.json")}, {}
    for rule in load_csv("disease_rules.csv"):
        rules.setdefault(rule["disease"], []).append(rule)
    return load_json("kept_recipes.json"), millets, rules


def kind(name):
    return next((k for pattern, k in KINDS if pattern.search(name)), None)


def same_dish(recipe, swap):
    """True for samosa -> millet samosa. False for samosa -> kachori, which is only similar."""
    wanted = kind(recipe["name"])
    return wanted is not None and wanted == kind(swap["name"])


def sweet_and_savoury(original, swap, dish):
    """True if one is sweet and the other is not, such as butter cookies against cheese cookies."""
    if dish in DRINKS:
        return False
    low, high = sorted([comparable(original)["added_sugar_g"], comparable(swap)["added_sugar_g"]])
    return low < 0.5 and high > 2.5


def grain_weight(recipe):
    """Grams of grain, flour and dal in a recipe. This is what a millet can replace."""
    total = 0
    for item in recipe["ingredients"]:
        food = find_food(item["name"], item["phrase"])
        if food and GRAINS.search(food["food"]):
            total += grams(item, food) or 0
    return total


def ingredient_text(recipe):
    return " ; ".join(f"{i['name']} {i['phrase']}" for i in recipe["ingredients"])


def meat_in(recipe):
    """The first meat or fish found (stock counts too), or None for a vegetarian recipe."""
    found = MEAT.search(recipe["name"] + " ; " + ingredient_text(recipe))
    return found.group(0).lower() if found else None


def uses_sugar(rules):
    """True if the disease has a rule about added sugar. Only then does a missing sugar amount matter."""
    return any(rule["nutrient"] == "added_sugar_g" for rule in rules)


def quality(recipe, calc):
    """Compare our calories with the recipe's own calories."""
    expected = recipe.get("expected_total_kcal")
    return calc["total"]["kcal"] / expected if expected else None


def find_swaps(recipe, rules, millets):
    original = calculate(recipe, recipe["dish"])
    results, left_out = [], []
    for mid in recipe["millet_options"]:
        swap = millets.get(mid)
        if not swap:
            continue
        if not swap["supported"]:
            left_out.append((swap, ["millet not in our nutrition table yet"]))
            continue
        if bool(meat_in(recipe)) != bool(meat_in(swap)):
            left_out.append((swap, ["one recipe is vegetarian and the other is not"]))
            continue
        calc = calculate(swap, recipe["dish"])
        if calc["problems"]:
            left_out.append((swap, calc["problems"]))
            continue
        if calc["sugar_unknown"] and uses_sugar(rules):
            left_out.append((swap, ["no sugar amount listed, and this disease is scored on sugar"]))
            continue
        if calc["sugar_unknown"]:
            calc["notes"].append("no sugar amount listed, so adding sugar would change this score")
        if EGG.search(ingredient_text(swap)) and not EGG.search(ingredient_text(recipe)):
            calc["notes"].append("contains egg, but the original does not")
        if swap.get("note"):
            calc["notes"].append(swap["note"])
        points, details, skipped = score(original, calc, rules)
        if points is not None:
            if swap.get("less_certain"):
                less = [x.lower() for x in swap["millets"] if x in ("Foxtail", "Barnyard", "Proso")]
                calc["notes"].append(f"contains {' and '.join(less) or 'foxtail'} millet, whose data is less certain")
            results.append({"recipe": swap, "score": points, "details": details, "skipped": skipped, "notes": calc["notes"], "same": same_dish(recipe, swap) and not sweet_and_savoury(original, calc, recipe["dish"]),
                            "high": still_high(calc, rules)})
    results.sort(key=lambda r: (not r["same"], -r["score"]))     # same dish first, then best score
    if not SHOW_SIMILAR:
        results = [r for r in results if r["same"]]
    return original, results, left_out


MIN_EACH = 0           # with several conditions, a swap must score at least this for every one of them


def find_swaps_multi(recipe, rules_by_disease, millets):
    """Millet swaps for someone with one or more conditions.

    Each swap is scored for every condition. The combined score is the average of those scores.
    A swap is recommended only if the average is at least MIN_SCORE and it is not worse
    (below MIN_EACH) for any single condition.
    Returns (original, swaps, cannot_check), where cannot_check lists the conditions that need a
    sugar amount the original recipe does not give. If that list is not empty, nothing is recommended.
    """
    original = calculate(recipe, recipe["dish"])
    cannot_check = [d for d, rules in rules_by_disease.items() if original["sugar_unknown"] and uses_sugar(rules)]
    if cannot_check or not rules_by_disease:
        return original, [], cannot_check

    per_disease = {d: {r["recipe"]["id"]: r for r in find_swaps(recipe, rules, millets)[1]} for d, rules in rules_by_disease.items()}
    wanted = {}                                  # nutrient -> {"higher", "lower"}, from all chosen conditions
    for rules in rules_by_disease.values():
        for rule in rules:
            wanted.setdefault(rule["nutrient"], set()).add(rule["should_be"])

    swaps = []
    for mid in set.intersection(*(set(s) for s in per_disease.values())):
        scores = {d: per_disease[d][mid]["score"] for d in rules_by_disease}
        first = next(iter(per_disease.values()))[mid]
        values = {n: (old, new) for d in per_disease for n, old, new, _ in per_disease[d][mid]["details"]}
        details = []
        for n in NUTRIENTS:                      # one row per nutrient, in a fixed order
            if n not in values:
                continue
            old, new = values[n]
            change = (new - old) / max(new, old, BASE[n])
            if len(wanted[n]) > 1:
                details.append((n, old, new, None))          # one condition wants more, another wants less
            else:
                details.append((n, old, new, change if "higher" in wanted[n] else -change))
        swaps.append({"recipe": first["recipe"], "score": round(sum(scores.values()) / len(scores)), "scores": scores,
                      "worst": min(scores.values()), "details": details,
                      "skipped": sorted({x for d in per_disease for x in per_disease[d][mid]["skipped"]}),
                      "notes": list(dict.fromkeys(x for d in per_disease for x in per_disease[d][mid]["notes"])),
                      "high": list(dict.fromkeys(x for d in per_disease for x in per_disease[d][mid]["high"]))})
    swaps.sort(key=lambda s: (-s["score"], -s["worst"]))
    return original, swaps, []


def recommended(swaps):
    """The swaps worth suggesting: good on average and not worse for any chosen condition."""
    return [s for s in swaps if s["score"] >= MIN_SCORE and s["worst"] >= MIN_EACH]


def conflicts(rules_by_disease):
    """Nutrients where one chosen condition wants more and another wants less, such as protein for CKD and osteoporosis."""
    out = {}
    for d, rules in rules_by_disease.items():
        for rule in rules:
            out.setdefault(rule["nutrient"], {}).setdefault(rule["should_be"], []).append(d)
    return {n: sides for n, sides in out.items() if len(sides) > 1}


def pick(title, options):
    """Let the user choose by number. With a long list, they can type part of a name to search."""
    print(f"\n{title}")
    shown = list(range(len(options)))
    if len(options) > 40:
        shown = []
        print(f"There are {len(options)}. Type part of a name to search (for example: idli), or 'all' to see the full list.")
    while True:
        for n, index in enumerate(shown, 1):
            print(f"  {n:>3}. {options[index]}")
        answer = input("Type a number, part of a name, or q to quit: ").strip().lower()
        if answer == "q":
            sys.exit()
        if answer.isdigit():
            if 1 <= int(answer) <= len(shown):
                return shown[int(answer) - 1]
            print("That number is not in the list.")
        elif answer:
            found = [i for i, option in enumerate(options) if answer == "all" or answer in option.lower()]
            if found:
                shown = found
                print(f"{len(found)} found:")
            else:
                print(f"Nothing found for '{answer}'. Try another word.")


def show_swap(rank, r):
    print(f"\n{rank}. {r['recipe']['name']} ({r['recipe']['id']})   score {r['score']:+d} out of 100")
    for n, old, new, change in r["details"]:
        unit = "kcal per 100 g" if n == "kcal" else n.rsplit("_", 1)[1] + " per 100 kcal"
        word = "better" if change > 0.1 else "worse" if change < -0.1 else "about same"
        digits = 2 if max(old, new) < 1 else 1
        print(f"     {LABEL[n]:<14} {old:8.{digits}f} -> {new:8.{digits}f} {unit:<15} {word}")
    if r["high"]:
        print(f"     WARNING: still high in {', '.join(r['high']).lower()}. Better than the original, but not a healthy choice.")
    if r["skipped"]:
        print(f"     Not scored: {', '.join(r['skipped'])} (salt amount missing)")
    for note in r["notes"]:
        print(f"     Note: {note}")


def show(recipe, disease, rules, millets):
    original, results, left_out = find_swaps(recipe, rules, millets)
    print(f"\n{'=' * 64}\n{recipe['name']}  ->  best millet swaps for {disease}\n{'=' * 64}")
    if original["sugar_unknown"] and uses_sugar(rules):
        print("This recipe lists no sugar amount, so it cannot be compared for this disease.")
        return
    shown = []
    for title, same in (("SAME DISH", True), ("SIMILAR DISHES", False)):
        group = [r for r in results if r["same"] == same]
        if not group:
            continue
        good = [r for r in group if r["score"] >= MIN_SCORE][:3]
        shown += good
        print(f"\n{title}")
        if not good:
            print(f"  No suitable swap. The closest was {group[0]['recipe']['name']} ({group[0]['score']:+d}), which is below +{MIN_SCORE}.")
        for rank, r in enumerate(good, 1):
            show_swap(rank, r)
    if not results:
        print("No millet recipe could be compared.")
    others = [r for r in results if r not in shown]
    if others:
        print("\nOther millet recipes compared:")
        for r in others:
            print(f"  {r['recipe']['name']} ({r['score']:+d})")
    if left_out:
        print("\nNot compared:")
        for swap, reasons in left_out:
            print(f"  {swap['name']}: {'; '.join(reasons)}")
    print("\nNot medical advice. Please check with a doctor or dietitian.")


def usable(recipe):
    calc = calculate(recipe, recipe["dish"])
    if calc["problems"]:
        return False, "; ".join(calc["problems"])
    if grain_weight(recipe) < MIN_GRAIN:
        return False, "no grain, flour or dal for a millet to replace"
    ratio = quality(recipe, calc)
    if ratio and not 0.7 <= ratio <= 1.3:
        return False, f"our calories are {ratio:.0%} of the recipe's own calories"
    return True, "" if ratio else "calories not checked"


def ready_recipes(recipes, millets, rules):
    """Recipes that can be compared, without letting one dish fill the list."""
    any_rules, by_dish = next(iter(rules.values())), {}
    for r in recipes:
        if usable(r)[0] and find_swaps(r, any_rules, millets)[1]:
            by_dish.setdefault(r["dish"], []).append(r)

    def error(r):
        ratio = quality(r, calculate(r, r["dish"]))
        return abs(ratio - 1) if ratio else 1
    everything = sum(map(len, by_dish.values()))
    chosen = [r for group in by_dish.values() for r in sorted(group, key=error)[:MAX_PER_DISH or None]]
    return sorted(chosen, key=lambda r: (r["dish"], r["name"])), everything


def main():
    recipes, millets, rules = load_all()
    ready, everything = ready_recipes(recipes, millets, rules)
    meat = sum(bool(meat_in(r)) for r in recipes)
    print(f"{everything} of {len(recipes)} recipes are ready to compare.")
    if len(ready) < everything:
        print(f"Showing {len(ready)}: at most {MAX_PER_DISH} of each dish, so muffins and brownies don't fill the list.")
    if meat:
        print(f"{meat} recipes contain meat or fish. Our millet recipes are vegetarian, so these are left out.")
    while ready:
        recipe = ready[pick("Which recipe do you want to replace?", [f"{r['name']}  [no. {r['recipe_db_id']}]" for r in ready])]
        disease = list(rules)[pick("Which disease?", list(rules))]
        show(recipe, disease, rules[disease], millets)
        if input("\nPress Enter for another recipe, or q to quit: ").strip().lower() == "q":
            break


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, EOFError):
        print()
