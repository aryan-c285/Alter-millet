# Millet Swap

Pick one or more dishes and health conditions, and the app suggests millet versions of the same dishes.
It compares the ingredients and nutrition of both recipes. Built with Python and Streamlit.

## Run it on your computer

You need Python 3.9 or newer. Open a terminal in this folder and run:

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app opens at http://localhost:8501. Press Ctrl+C in the terminal to stop it.

## Run it on a server

```
python -m pip install -r requirements.txt
python -m streamlit run app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true
```

Then open `http://SERVER-ADDRESS:8501`. The server's firewall must allow port 8501.

## How the score works

Each condition has rules about nutrients, such as "more fibre" or "less sodium". They are in `disease_rules.csv`.
The app calculates the nutrition of both recipes from their ingredients and scores the change:

- from -100 (much worse) to +100 (much better)
- only swaps that score +10 or more are suggested
- nutrients are compared per 100 kcal, and calories per 100 g of ingredients

You can choose up to 5 dishes and up to 3 conditions. With several conditions:

- the swap is scored for each condition, and the combined score is their average
- a swap is suggested only if the combined score is +10 or more and it is not worse (below 0) for any condition
- if two conditions want opposite things (CKD wants less protein, osteoporosis wants more), the app says so

## Files

| File | What it is |
|---|---|
| `app.py` | The Streamlit page |
| `millet_swap.py` | Calculates nutrition and scores |
| `kept_recipes.json` | Original recipes from RecipeDB |
| `millet_recipes.json` | Millet recipes |
| `foods.csv` | Nutrition values, mainly from the Indian Food Composition Tables 2017 |
| `disease_rules.csv` | Nutrient rules for the 10 conditions |
| `run_tests.py` | Automatic checks: `python run_tests.py` |

This is a student research project and not medical advice.
