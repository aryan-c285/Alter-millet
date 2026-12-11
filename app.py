"""Millet Swap: a Streamlit app that finds millet versions of dishes for one or more health conditions.

Run it with:  streamlit run app.py
The scoring is in millet_swap.py. This file only draws the page.
"""
import streamlit as st

import millet_swap as ms

MAX_DISHES = 5        # how many dishes can be chosen at once
MAX_CONDITIONS = 3    # how many health conditions can be chosen at once

st.set_page_config(page_title="Millet Swap", page_icon="🌾", layout="wide")

st.html("""
<style>
.block-container {max-width: 1100px; padding-top: 3.5rem;}
.banner {background: #163c32; color: #fff; padding: 24px 36px; border-radius: 0 0 22px 22px;}
.banner h1 {color: #fff; margin: 0; padding: 0; font-size: 2.5rem;}
.banner p {color: #e6f0df; margin: 4px 0 0; font-size: 1.1rem;}
[class*="st-key-top_"] {background: #e8f2e6; border-color: #b9cfbb; border-radius: 12px;}
[data-testid="stMetric"] {background: #f8f8f3; border: 1px solid #c3d3c4; border-radius: 10px; padding: 12px 16px;}
</style>
""")

UNITS = {n: "kcal" if n == "kcal" else n.rsplit("_", 1)[1] for n in ms.NUTRIENTS}
SCORE_HELP = ("From -100 (much worse) to +100 (much better). With several conditions, this is the average of "
              "their scores, and the swap must not be worse for any of them.")


@st.cache_data
def load():
    recipes, millets, rules = ms.load_all()
    ready, _ = ms.ready_recipes(recipes, millets, rules)
    return ready, millets, rules


def amount(value, nutrient):
    digits = 0 if value >= 100 else 1 if value >= 1 or value == 0 else 2
    return f"{value:.{digits}f} {UNITS[nutrient]}"


def word(nutrient, old, new):
    if new > old:
        return f"More {ms.LABEL[nutrient].lower()}"
    return f"{'Fewer' if nutrient == 'kcal' else 'Less'} {ms.LABEL[nutrient].lower()}"


def scores_line(swap):
    return " · ".join(f"{d} {s:+d}" for d, s in swap["scores"].items())


def show_swap(recipe, original, swap, clash):
    """The comparison for one millet swap."""
    better = [word(n, old, new) for n, old, new, c in swap["details"] if c is not None and c > 0.1]
    worse = [word(n, old, new) for n, old, new, c in swap["details"] if c is not None and c < -0.1]
    mixed = [f"{word(n, old, new)} (better for {', '.join(clash[n]['higher' if new > old else 'lower'])}, "
             f"worse for {', '.join(clash[n]['lower' if new > old else 'higher'])})"
             for n, old, new, c in swap["details"] if c is None and abs(new - old) / max(new, old, ms.BASE[n]) > 0.1]
    if better:
        st.markdown("**Better:** " + " · ".join(better))
    if worse:
        st.markdown("**Trade-offs:** " + " · ".join(worse))
    if mixed:
        st.markdown("**Mixed:** " + " · ".join(mixed))
    if swap["high"]:
        st.warning(f"This millet version is still high in {' and '.join(swap['high']).lower()}.")

    nutrition, ingredients, values = st.tabs(["Nutrition", "Ingredients", "All values"])

    with nutrition:
        details = swap["details"]
        for start in range(0, len(details), 4):
            for column, (nutrient, old, new, change) in zip(st.columns(4), details[start:start + 4]):
                # Green means better for the chosen conditions, red means worse, grey means no real change or mixed
                more_is_better = change is not None and (change > 0) == (new > old)
                colour = "off" if change is None or abs(change) <= 0.1 else "normal" if more_is_better else "inverse"
                gap = amount(abs(new - old), nutrient)
                gap = None if float(gap.split()[0]) == 0 else f"{'+' if new > old else '-'}{gap}"
                column.metric(ms.LABEL[nutrient], amount(new, nutrient), gap, delta_color=colour)
                column.caption(f"Original: {amount(old, nutrient)}")
        st.caption("Nutrients are per 100 kcal. Calories are per 100 g of ingredients.")

    with ingredients:
        left, right = st.columns(2)
        for column, title, dish in ((left, "Original dish", recipe), (right, "Millet version", swap["recipe"])):
            column.markdown(f"**{title}: {dish['name']}**")
            column.markdown("\n".join(f"- {item['phrase']}" for item in dish["ingredients"]))

    with values:
        new = ms.comparable(ms.calculate(swap["recipe"], recipe["dish"]))
        old = ms.comparable(original)
        st.table([{"Nutrient": ms.LABEL[n], "Original dish": amount(old[n], n), "Millet version": amount(new[n], n)} for n in ms.NUTRIENTS])
        for note in swap["notes"]:
            st.caption(f"Note: {note}.")
        if swap["skipped"]:
            st.caption(f"Not scored: {', '.join(swap['skipped']).lower()}, because a salt amount is missing.")


def why_none(cannot_check, swaps):
    """Explain why a dish has no recommended swap."""
    if cannot_check:
        return (f"This recipe does not list a sugar amount, so it cannot be checked for {', '.join(cannot_check)}.")
    if not swaps:
        return "No millet version of this dish could be compared."
    closest = swaps[0]
    if closest["score"] >= ms.MIN_SCORE:
        worst = min(closest["scores"], key=closest["scores"].get)
        return (f"The closest, {closest['recipe']['name']}, is better on average ({closest['score']:+d}) "
                f"but worse for {worst} ({closest['scores'][worst]:+d}).")
    return f"No millet version is clearly better. The closest, {closest['recipe']['name']}, scores {closest['score']:+d}."


ready, millets, rules = load()
names = [r["name"] for r in ready]
conditions = list(rules)
label = lambda i: f"{names[i]} (RecipeDB {ready[i]['recipe_db_id']})" if names.count(names[i]) > 1 else names[i]

with st.sidebar:
    st.subheader("Your selections")
    chosen = st.multiselect("Original dishes", range(len(ready)), format_func=label, max_selections=MAX_DISHES,
                            default=[names.index(n) for n in ("Methi Dosa", "Vegetable Idli") if n in names],
                            help=f"Click and type to search, for example: idli. Up to {MAX_DISHES} dishes.")
    picked = st.multiselect("Health conditions", conditions, max_selections=MAX_CONDITIONS,
                            default=[c for c in ("Type 2 Diabetes", "Hypertension") if c in conditions],
                            help=f"Choose every condition that applies, up to {MAX_CONDITIONS}.")
    st.caption("BTP research demo. Rankings follow the project's nutrient rules.")

st.html("""<div class="banner"><h1>Millet Swap</h1>
<p>Find millet versions of familiar dishes for your health conditions.</p></div>""")

if not chosen or not picked:
    st.info("Choose at least one dish and one health condition in the sidebar.")
    st.stop()

chosen_rules = {c: rules[c] for c in picked}
clash = ms.conflicts(chosen_rules)
for nutrient, sides in clash.items():
    st.info(f"{', '.join(sides['lower'])} needs less {ms.LABEL[nutrient].lower()} and {', '.join(sides['higher'])} needs more, "
            f"so a change in {ms.LABEL[nutrient].lower()} helps one and counts against the other.")

results = []
for i in chosen:
    original, swaps, cannot_check = ms.find_swaps_multi(ready[i], chosen_rules, millets)
    results.append((ready[i], original, swaps, ms.recommended(swaps), cannot_check))

if len(results) > 1:
    st.subheader("Summary")
    st.table([{"Original dish": recipe["name"],
               "Best millet swap": good[0]["recipe"]["name"] if good else "No suitable swap",
               "Score": f"{good[0]['score']:+d}" if good else ""} for recipe, _, _, good, _ in results])

for number, (recipe, original, swaps, good, cannot_check) in enumerate(results):
    st.header(recipe["name"])
    st.caption(f"RecipeDB {recipe['recipe_db_id']} · {ms.kind(recipe['name']).capitalize()} · {', '.join(picked)}")

    if not good:
        st.info(why_none(cannot_check, swaps))
    else:
        with st.container(border=True, key=f"top_{number}"):
            left, right = st.columns([4, 1], vertical_alignment="center")
            left.caption("TOP MATCH")
            left.subheader(good[0]["recipe"]["name"])
            if len(picked) > 1:
                left.caption("Score for each condition: " + scores_line(good[0]))
            right.metric("Combined score" if len(picked) > 1 else "Score", f"{good[0]['score']:+d}", help=SCORE_HELP)
            show_swap(recipe, original, good[0], clash)

        if len(good) > 1:
            st.subheader("Other alternatives")
            for swap in good[1:]:
                with st.expander(f"{swap['recipe']['name']} · Score {swap['score']:+d}"):
                    if len(picked) > 1:
                        st.caption("Score for each condition: " + scores_line(swap))
                    show_swap(recipe, original, swap, clash)
    if number < len(results) - 1:
        st.divider()
