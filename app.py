import os
from datetime import datetime

import pandas as pd
import requests
import streamlit as st

from ai import explain_estimate, extract_inputs
from research import fetch_gdp_per_capita, fetch_population, research_market
from tam_engine import TamInputs, calculate_range, calculate_tam


st.set_page_config(page_title="PRISM TAM", page_icon="📊", layout="wide")
st.title("PRISM | AI Market Sizing Tool")
st.caption(
    "A transparent, reusable TAM proof of concept with live public-data research."
)


def get_secret(name: str, default: str = "") -> str:
    try:
        return st.secrets.get(name, os.getenv(name, default))
    except FileNotFoundError:
        return os.getenv(name, default)


api_key = get_secret("OPENAI_API_KEY")
model = get_secret("OPENAI_MODEL", "gpt-4o-mini")

with st.sidebar:
    st.header("Research settings")
    broad_question = st.text_area(
        "Broad TAM question",
        "What is the annual TAM for outsourced tea products in USA?",
        height=95,
    )
    if st.button("Extract inputs", use_container_width=True):
        try:
            extracted = extract_inputs(broad_question, api_key, model)
            st.session_state["extracted"] = extracted
            if api_key:
                st.success("AI extraction complete.")
            else:
                st.info("Rule-based extraction used; add an OpenAI key for AI extraction.")
        except (requests.RequestException, ValueError, KeyError) as exc:
            st.error(f"Input extraction failed: {exc}")

    st.divider()
    st.subheader("TAM inputs")
    extracted = st.session_state.get("extracted", {})
    category = st.text_input(
        "Service category", extracted.get("category", "Outsourced tea products")
    )
    geography = st.text_input("Geography", extracted.get("geography", "USA"))
    segment = st.text_input(
        "Target customer segment",
        extracted.get("segment", "All consumers"),
    )
    base_year = st.number_input(
        "Base year",
        min_value=2000,
        max_value=2035,
        value=int(extracted.get("base_year", datetime.now().year)),
        step=1,
    )

    st.divider()
    st.subheader("Editable assumptions")
    segment_share = st.slider(
        "Target segment share", 0.0, 1.0, 0.50, 0.01, format="percent"
    )
    annual_spend = st.number_input(
        "Annual spend per eligible customer (USD)",
        min_value=0.0,
        value=250.0,
        step=10.0,
    )
    category_share = st.slider(
        "Selected category share of spend",
        0.0,
        1.0,
        0.15,
        0.01,
        format="percent",
    )
    addressable_share = st.slider(
        "Addressable provider share",
        0.0,
        1.0,
        0.30,
        0.01,
        format="percent",
    )
    population_growth = st.slider(
        "Annual population growth assumption",
        -0.05,
        0.10,
        0.01,
        0.005,
        format="percent",
    )
    uncertainty = st.slider(
        "Uncertainty around central estimate",
        0.0,
        0.75,
        0.30,
        0.05,
        format="percent",
    )


if not category or not geography:
    st.warning("Enter both a service category and geography.")
    st.stop()

population_data = None
gdp_data = None
population_error = None
gdp_error = None

with st.spinner("Fetching live public data..."):
    try:
        population_data = fetch_population(geography)
    except (requests.RequestException, LookupError, ValueError) as exc:
        population_error = str(exc)

    try:
        gdp_data = fetch_gdp_per_capita(geography)
    except (requests.RequestException, LookupError, ValueError) as exc:
        gdp_error = str(exc)

if population_error:
    st.error(f"Population lookup failed: {population_error}")
    st.stop()

source_year = int(population_data["source_year"])
years_from_source = int(base_year) - source_year
tam_inputs = TamInputs(
    population=float(population_data["value"]),
    segment_share=float(segment_share),
    annual_spend_per_customer=float(annual_spend),
    category_share=float(category_share),
    addressable_share=float(addressable_share),
    population_growth=float(population_growth),
    years_from_source=years_from_source,
)
result = calculate_tam(tam_inputs)
range_result = calculate_range(result["tam"], uncertainty)

st.subheader("Central TAM estimate")
col1, col2, col3 = st.columns(3)
col1.metric("TAM (USD)", f"${result['tam']:,.0f}")
col2.metric("Low estimate", f"${range_result['low']:,.0f}")
col3.metric("High estimate", f"${range_result['high']:,.0f}")

st.markdown(
    f"**Formula:** Population at {base_year} × Target segment share × "
    "Annual spend/customer × Category share × Addressable provider share"
)

st.code(
    f"TAM = {result['population_at_base_year']:,.0f} × "
    f"{segment_share:.2f} × ${annual_spend:,.2f} × "
    f"{category_share:.2f} × {addressable_share:.2f} "
    f"= ${result['tam']:,.0f}",
    language="text",
)

st.subheader("Calculation audit trail")
audit = pd.DataFrame(
    [
        ("Population source year", population_data["value"], "Sourced"),
        ("Population at base year", result["population_at_base_year"], "Calculated"),
        ("Eligible customers", result["eligible_customers"], "Calculated"),
        ("Category spend", result["category_spend"], "Calculated"),
        ("Central TAM", result["tam"], "Calculated"),
    ],
    columns=["Step", "Value", "Status"],
)
st.dataframe(audit, use_container_width=True, hide_index=True)

st.subheader("Source and assumption provenance")
source_rows = [
    {
        "Input": "Population",
        "Value": population_data["value"],
        "Source date": population_data["source_year"],
        "Source": population_data["source_name"],
        "Link": population_data["source_url"],
        "Status": "Sourced fact",
    },
    {
        "Input": "GDP per capita (context)",
        "Value": gdp_data["value"] if gdp_data else "Unavailable",
        "Source date": gdp_data["source_year"] if gdp_data else "N/A",
        "Source": gdp_data["source_name"] if gdp_data else "N/A",
        "Link": gdp_data["source_url"] if gdp_data else "",
        "Status": "Sourced fact" if gdp_data else "Missing",
    },
    {
        "Input": "Target segment share",
        "Value": segment_share,
        "Source date": "N/A",
        "Source": "User assumption",
        "Link": "",
        "Status": "Assumption",
    },
    {
        "Input": "Annual spend per customer",
        "Value": annual_spend,
        "Source date": "N/A",
        "Source": "User assumption",
        "Link": "",
        "Status": "Assumption",
    },
]
st.dataframe(pd.DataFrame(source_rows), use_container_width=True, hide_index=True)

if gdp_error:
    st.caption(f"GDP context unavailable: {gdp_error}")

st.subheader("Live source research")
with st.spinner("Searching public web sources..."):
    try:
        sources = research_market(category, geography, segment)
    except (requests.RequestException, ValueError) as exc:
        sources = []
        st.error(f"Live source research failed: {exc}")

if sources:
    source_df = pd.DataFrame(sources)
    source_df["date"] = source_df["source_date"].fillna(source_df["retrieved_at"])
    source_df["date_type"] = source_df["source_date"].apply(
        lambda value: "Source date" if value else "Retrieved date"
    )
    st.dataframe(
        source_df[
            ["title", "url", "source_type", "date", "date_type", "snippet"]
        ],
        use_container_width=True,
        hide_index=True,
    )
else:
    st.warning("No live web sources returned. Do not treat the estimate as sourced.")

st.subheader("AI explanation")
assumptions = {
    "segment_share": segment_share,
    "annual_spend_per_customer": annual_spend,
    "category_share": category_share,
    "addressable_share": addressable_share,
    "population_growth": population_growth,
    "uncertainty": uncertainty,
}
try:
    st.write(explain_estimate(api_key, model, category, geography, assumptions))
except (requests.RequestException, ValueError, KeyError) as exc:
    st.error(f"AI explanation failed: {exc}")

st.caption(
    "This is a decision-support proxy, not a sourced market report. "
    "Validate assumptions before using the estimate externally."
)
