# PRISM | AI Market Sizing Tool

A two-day hackathon proof of concept that turns a broad TAM question into an
auditable, top-down estimate.

## Run locally

```powershell
python -m pip install -r requirements.txt
streamlit run app.py
```

Open the local URL printed by Streamlit.

## Optional AI

The app works without an API key using deterministic query parsing and
explanation. To enable LLM-assisted parsing and explanation:

```powershell
$env:OPENAI_API_KEY = "your-key"
$env:OPENAI_MODEL = "gpt-4o-mini"
streamlit run app.py
```

For Streamlit Community Cloud, add `OPENAI_API_KEY` to app Secrets. Never commit
the key.

## Calculation

```text
TAM = Population at base year
      x Target segment share
      x Annual spend per eligible customer
      x Selected category share of spend
      x Addressable provider share
```

Population is fetched live from the World Bank. The app also retrieves a live
GDP-per-capita context value and runs public web searches for market-research
sources. Spend and share values are explicit assumptions because no reliable
universal source exists for arbitrary service categories.

The app distinguishes sourced facts, assumptions, calculated values, missing
data, source dates, and retrieval dates. It intentionally does not fabricate
citations or market figures.

## Deploy on GitHub

1. Create a GitHub repository.
2. Push this folder.
3. Deploy with Streamlit Community Cloud, or use any Python hosting platform.
4. Add `OPENAI_API_KEY` as a secret only if you want AI-assisted parsing.

## Tests

```powershell
python -m unittest discover -s tests -v
```
