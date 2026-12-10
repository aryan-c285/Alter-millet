"""Millet Swap: a Streamlit app that finds a millet version of a dish for a health condition.

Run it with:  streamlit run app.py
The scoring is in millet_swap.py. This file only draws the page.
"""
import streamlit as st

import millet_swap as ms

st.set_page_config(page_title="Millet Swap", page_icon="🌾", layout="wide")

st.html("""
<style>
.block-container {max-width: 1100px; padding-top: 3.5rem;}
.banner {background: #163c32; color: #fff; padding: 24px 36px; border-radius: 0 0 22px 22px;}
.banner h1 {color: #fff; margin: 0; padding: 0; font-size: 2.5rem;}
.banner p {color: #e6f0df; margin: 4px 0 0; font-size: 1.1rem;}
.st-key-top_match {background: #e8f2e6; border-color: #b9cfbb; border-radius: 12px;}
[data-testid="stMetric"] {background: #f8f8f3; border: 1px solid #c3d3c4; border-radius: 10px; padding: 12px 16px;}
</style>
""")

UNITS = {n: "kcal" if n == "kcal" else n.rsplit("_", 1)[1] for n in ms.NUTRIENTS}
SCORE_HELP = "From -100 (much worse) to +100 (much better). It checks the nutrients that matter for this condition."


@st.cache_data
def load():
    recipes, millets, rules = ms.load_all()
    ready, _ = ms.ready_recipes(recipes, millets, rules)
    return ready, millets, rules


def amount(value, nutrient):
    digits = 0 if value >= 100 else 1 if value >= 1 or value == 0 else 2
    return f"{value:.{digits}f} {UNITS[nutrient]}"


def changes(swap, better):
    """The nutrients that got better (or worse), such as 'More fibre · Less sodium'."""
    words = []
    for nutrient, old, new, change in swap["details"]:
        if (change > 0.1) if better else (change < -0.1):
            less = "Fewer" if nutrient == "kcal" else "Less"
            words.append(f"{'More' if new > old else less} {ms.LABEL[nutrient].lower()}")
    return " · ".join(words)


def show_swap(recipe, original, swap):
    """The comparison for one millet swap."""
    better, worse = changes(swap, True), changes(swap, False)
    if better:
        st.markdown(f"**Better:** {better}")
    if worse:
        st.markdown(f"**Trade-offs:** {worse}")

    if swap["high"]:
        st.warning(f"This millet version is still high in {' and '.join(swap['high']).lower()}.")

    nutrition, ingredients, values = st.tabs(["Nutrition", "Ingredients", "All values"])

    with nutrition:
        columns = st.columns(max(4, len(swap["details"])))
        for column, (nutrient, old, new, change) in zip(columns, swap["details"]):
            # Green means better for this condition and red means worse
            more_is_better = (change > 0) == (new > old)
            colour = "off" if abs(change) <= 0.1 else "normal" if more_is_better else "inverse"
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


def best(recipe, rule):
    """The millet swaps worth recommending, best first. Empty if there are none."""
    original, swaps, _ = ms.find_swaps(recipe, rule, millets)
    if original["sugar_unknown"] and ms.uses_sugar(rule):
        return original, []
    return original, [s for s in swaps if s["score"] >= ms.MIN_SCORE]


ready, millets, rules = load()
names = [r["name"] for r in ready]
conditions = list(rules)

with st.sidebar:
    st.subheader("Your selections")
    choice = st.selectbox("Original dish", range(len(ready)), index=names.index("Methi Dosa") if "Methi Dosa" in names else 0,
                          format_func=lambda i: f"{names[i]} (RecipeDB {ready[i]['recipe_db_id']})" if names.count(names[i]) > 1 else names[i],
                          help="Click and type to search, for example: idli")
    condition = st.selectbox("Health condition", conditions, index=conditions.index("Type 2 Diabetes"))
    st.caption("BTP research demo. Rankings follow the project's nutrient rules.")

st.html("""<div class="banner"><h1>Millet Swap</h1>
<p>Find a millet version of a familiar dish for your health condition.</p></div>""")

recipe = ready[choice]
original, good = best(recipe, rules[condition])

st.header(recipe["name"])
st.caption(f"RecipeDB {recipe['recipe_db_id']} · {ms.kind(recipe['name']).capitalize()} · {condition}")

if not good:
    if original["sugar_unknown"] and ms.uses_sugar(rules[condition]):
        st.info("This recipe does not list a sugar amount, so it cannot be compared for this condition.")
    else:
        st.info(f"No millet version of this dish is clearly better for {condition}.")
    others = [c for c in conditions if best(recipe, rules[c])[1]]
    if others:
        st.markdown("This dish has a good millet swap for: " + ", ".join(others) + ".")
else:
    with st.container(border=True, key="top_match"):
        left, right = st.columns([4, 1], vertical_alignment="center")
        left.caption("TOP MATCH")
        left.subheader(good[0]["recipe"]["name"])
        right.metric("Score", f"{good[0]['score']:+d}", help=SCORE_HELP)
        show_swap(recipe, original, good[0])

    if len(good) > 1:
        st.subheader("Other alternatives")
        for swap in good[1:]:
            with st.expander(f"{swap['recipe']['name']} · Score {swap['score']:+d}"):
                show_swap(recipe, original, swap)
