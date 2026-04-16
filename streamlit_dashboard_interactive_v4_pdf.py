
import pandas as pd
import streamlit as st
import plotly.express as px
from io import BytesIO
from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
from reportlab.lib.styles import getSampleStyleSheet

st.set_page_config(page_title="Interactive World Bank Dashboard", layout="wide")

APP_VERSION = "v4_pdf_summary"
ROW_SEX_OPTIONS = ["Male", "Female", "Combined"]
HEADER_SEX_OPTIONS = ["None", "Male", "Female", "Combined"]

@st.cache_data
def load_data(path_or_file):
    df = pd.read_csv(path_or_file)
    numeric_cols = [
        "Year",
        "Development_Score",
        "Adult literacy rate, population 15+ years, both sexes (%)",
        "Adjusted net enrolment rate, primary, both sexes (%)",
        "External debt stocks (% of GNI)",
        "External debt stocks, total (DOD, current US$)",
        "Gini index (World Bank estimate)",
        "Income share held by lowest 20%",
        "Poverty headcount ratio at $1.90 a day (2011 PPP) (% of population)",
        "Cluster",
    ]
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.dropna(subset=["Country Name", "Country Code", "Year"]).copy()
    df["Country Name"] = df["Country Name"].astype(str).str.strip()
    df["Country Code"] = df["Country Code"].astype(str).str.strip()
    df["Year"] = df["Year"].astype(int)
    return df

def build_country_table(df: pd.DataFrame) -> pd.DataFrame:
    grouped = (
        df.groupby(["Country Name", "Country Code"], as_index=False)
          .agg(Year=("Year", "max"))
          .sort_values(["Country Name", "Country Code"])
          .reset_index(drop=True)
    )
    grouped["Sex"] = "Combined"
    grouped["Select"] = False
    return grouped[["Country Name", "Country Code", "Year", "Sex", "Select"]]

def infer_header_state(editor_df: pd.DataFrame) -> str:
    vals = editor_df["Sex"].dropna().unique().tolist()
    if len(vals) == 1 and vals[0] in ROW_SEX_OPTIONS:
        return vals[0]
    return "None"

def metric_text(series: pd.Series) -> str:
    if series is None or series.empty or not series.notna().any():
        return "N/A"
    return f"{series.mean():.2f}"

def build_pdf_summary(active_df: pd.DataFrame, selected_count: int, visible_count: int, sex_header_state: str) -> bytes:
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=40, leftMargin=40, topMargin=40, bottomMargin=36)
    styles = getSampleStyleSheet()
    story = []

    title = Paragraph("World Bank Interactive Dashboard Summary", styles["Title"])
    story.append(title)
    story.append(Spacer(1, 10))

    intro = Paragraph(
        "This summary was generated from the active rows currently shown in the Streamlit dashboard selection workflow.",
        styles["BodyText"],
    )
    story.append(intro)
    story.append(Spacer(1, 12))

    dev_col = "Development_Score"
    lit_col = "Adult literacy rate, population 15+ years, both sexes (%)"
    pov_col = "Poverty headcount ratio at $1.90 a day (2011 PPP) (% of population)"
    debt_col = "External debt stocks (% of GNI)"

    summary_rows = [
        ["Measure", "Value"],
        ["Countries in current table", str(visible_count)],
        ["Selected rows", str(selected_count)],
        ["Unique active countries", str(active_df["Country Name"].nunique() if not active_df.empty else 0)],
        ["Sex header state", sex_header_state],
        ["Average Development Score", metric_text(active_df[dev_col]) if dev_col in active_df.columns else "N/A"],
        ["Average Literacy", metric_text(active_df[lit_col]) if lit_col in active_df.columns else "N/A"],
        ["Average Poverty", metric_text(active_df[pov_col]) if pov_col in active_df.columns else "N/A"],
        ["Average Debt (% of GNI)", metric_text(active_df[debt_col]) if debt_col in active_df.columns else "N/A"],
    ]

    summary_table = Table(summary_rows, colWidths=[230, 220])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1f3b73")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("BACKGROUND", (0, 1), (-1, -1), colors.whitesmoke),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 16))

    story.append(Paragraph("Active Row Preview", styles["Heading2"]))
    preview_cols = [c for c in [
        "Country Name", "Country Code", "Year", "Sex", dev_col, lit_col, pov_col, debt_col
    ] if c in active_df.columns]

    preview_df = active_df[preview_cols].copy().head(12) if preview_cols else pd.DataFrame()
    if preview_df.empty:
        story.append(Paragraph("No active rows available.", styles["BodyText"]))
    else:
        table_rows = [preview_df.columns.tolist()]
        for _, row in preview_df.iterrows():
            formatted = []
            for val in row.tolist():
                if pd.isna(val):
                    formatted.append("N/A")
                elif isinstance(val, float):
                    formatted.append(f"{val:.2f}")
                else:
                    formatted.append(str(val))
            table_rows.append(formatted)

        preview_table = Table(table_rows, repeatRows=1)
        preview_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2f5597")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("BACKGROUND", (0, 1), (-1, -1), colors.white),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.grey),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(preview_table)

    doc.build(story)
    pdf = buffer.getvalue()
    buffer.close()
    return pdf

st.title("Interactive Country-Year Selection Dashboard")
st.caption("One row per country. Choose a year from the dropdown, choose sex per row, or apply one sex to all rows from the sex header dropdown.")

uploaded_file = st.sidebar.file_uploader("Upload final_worldbank_ml_data.csv", type=["csv"])
default_path = st.sidebar.text_input("Or enter local CSV path", value="final_worldbank_ml_data.csv")

if uploaded_file is not None:
    raw_df = load_data(uploaded_file)
else:
    try:
        raw_df = load_data(default_path)
    except Exception as e:
        st.error(f"Could not load data: {e}")
        st.stop()

all_years = sorted(raw_df["Year"].unique().tolist())

if st.session_state.get("_app_version") != APP_VERSION:
    st.session_state["_app_version"] = APP_VERSION
    st.session_state["editor_df"] = build_country_table(raw_df)
    st.session_state["sex_header_choice"] = "None"

if "editor_df" not in st.session_state:
    st.session_state["editor_df"] = build_country_table(raw_df)
if "sex_header_choice" not in st.session_state:
    st.session_state["sex_header_choice"] = "None"

base_master = st.session_state["editor_df"].copy()

st.sidebar.header("Filters")
country_filter_options = sorted(base_master["Country Name"].dropna().unique().tolist())
selected_country_filter = st.sidebar.multiselect("Country Filter", country_filter_options)

min_year = int(raw_df["Year"].min())
max_year = int(raw_df["Year"].max())
year_range = st.sidebar.slider("Year Range", min_year, max_year, (min_year, max_year))

visible_df = base_master.copy()
if selected_country_filter:
    visible_df = visible_df[visible_df["Country Name"].isin(selected_country_filter)].copy()
visible_df = visible_df[(visible_df["Year"] >= year_range[0]) & (visible_df["Year"] <= year_range[1])].copy()

st.subheader("Interactive Selection Table")

head_cols = st.columns([3.2, 1.8, 1.2, 1.2, 1.2])
with head_cols[0]:
    st.markdown("**Country Name**")
with head_cols[1]:
    st.markdown("**Country Code**")
with head_cols[2]:
    st.markdown("**Year**")
with head_cols[3]:
    header_choice = st.selectbox(
        "Sex",
        HEADER_SEX_OPTIONS,
        index=HEADER_SEX_OPTIONS.index(st.session_state["sex_header_choice"]),
        key="sex_header_selector",
        help="Column-level sex dropdown: Male/Female/Combined applies to all visible rows. Mixed row values make this header become None.",
    )
with head_cols[4]:
    if st.button("Reset table"):
        st.session_state["editor_df"] = build_country_table(raw_df)
        st.session_state["sex_header_choice"] = "None"
        st.rerun()

if header_choice != st.session_state["sex_header_choice"]:
    st.session_state["sex_header_choice"] = header_choice
    if header_choice in ROW_SEX_OPTIONS:
        vis_idx = visible_df.set_index(["Country Name", "Country Code"]).index
        master = st.session_state["editor_df"].set_index(["Country Name", "Country Code"])
        master.loc[vis_idx, "Sex"] = header_choice
        st.session_state["editor_df"] = master.reset_index()
        visible_df = st.session_state["editor_df"].copy()
        if selected_country_filter:
            visible_df = visible_df[visible_df["Country Name"].isin(selected_country_filter)].copy()
        visible_df = visible_df[(visible_df["Year"] >= year_range[0]) & (visible_df["Year"] <= year_range[1])].copy()

edited_visible = st.data_editor(
    visible_df,
    hide_index=True,
    use_container_width=True,
    num_rows="fixed",
    column_order=["Country Name", "Country Code", "Year", "Sex", "Select"],
    column_config={
        "Country Name": st.column_config.TextColumn("Country Name", disabled=True),
        "Country Code": st.column_config.TextColumn("Country Code", disabled=True),
        "Year": st.column_config.SelectboxColumn("Year", options=all_years, required=True),
        "Sex": st.column_config.SelectboxColumn("Sex", options=ROW_SEX_OPTIONS, required=True),
        "Select": st.column_config.CheckboxColumn("Select"),
    },
    key="interactive_country_editor_v4",
)

master = st.session_state["editor_df"].set_index(["Country Name", "Country Code"])
edited_idx = edited_visible.set_index(["Country Name", "Country Code"])
for col in ["Year", "Sex", "Select"]:
    master.loc[edited_idx.index, col] = edited_idx[col]
st.session_state["editor_df"] = master.reset_index()

visible_now = st.session_state["editor_df"].copy()
if selected_country_filter:
    visible_now = visible_now[visible_now["Country Name"].isin(selected_country_filter)].copy()
visible_now = visible_now[(visible_now["Year"] >= year_range[0]) & (visible_now["Year"] <= year_range[1])].copy()
st.session_state["sex_header_choice"] = infer_header_state(visible_now)

selected_rows = st.session_state["editor_df"][st.session_state["editor_df"]["Select"]].copy()
working_rows = selected_rows.copy() if not selected_rows.empty else visible_now.copy()

merged = working_rows.merge(
    raw_df,
    on=["Country Name", "Country Code", "Year"],
    how="left"
)

st.markdown("---")
st.subheader("Selection Summary")
s1, s2, s3, s4 = st.columns(4)
s1.metric("Countries in Table", len(visible_now))
s2.metric("Selected Rows", len(selected_rows))
s3.metric("Unique Countries Active", working_rows["Country Name"].nunique() if not working_rows.empty else 0)
s4.metric("Sex Header State", st.session_state["sex_header_choice"])

pdf_bytes = build_pdf_summary(
    merged.copy(),
    selected_count=len(selected_rows),
    visible_count=len(visible_now),
    sex_header_state=st.session_state["sex_header_choice"],
)

st.download_button(
    label="Download PDF Summary",
    data=pdf_bytes,
    file_name="world_bank_dashboard_summary.pdf",
    mime="application/pdf",
)

if selected_rows.empty:
    st.info("No rows are checked right now, so the dashboard below is showing all currently visible rows.")

st.markdown("---")
st.subheader("Dashboard")

m1, m2, m3, m4 = st.columns(4)
m1.metric("Average Development Score", metric_text(merged["Development_Score"]) if "Development_Score" in merged.columns else "N/A")
m2.metric("Average Literacy", metric_text(merged["Adult literacy rate, population 15+ years, both sexes (%)"]) if 'Adult literacy rate, population 15+ years, both sexes (%)' in merged.columns else "N/A")
m3.metric("Average Poverty", metric_text(merged["Poverty headcount ratio at $1.90 a day (2011 PPP) (% of population)"]) if 'Poverty headcount ratio at $1.90 a day (2011 PPP) (% of population)' in merged.columns else "N/A")
m4.metric("Average Debt (% GNI)", metric_text(merged["External debt stocks (% of GNI)"]) if 'External debt stocks (% of GNI)' in merged.columns else "N/A")

c1, c2 = st.columns(2)
with c1:
    if "Development_Score" in merged.columns and merged["Development_Score"].notna().any():
        fig = px.bar(
            merged.sort_values("Development_Score", ascending=False),
            x="Country Name",
            y="Development_Score",
            color="Sex",
            hover_data=["Country Code", "Year"],
            title="Development Score by Active Rows",
        )
        st.plotly_chart(fig, use_container_width=True)

with c2:
    lit_col = "Adult literacy rate, population 15+ years, both sexes (%)"
    pov_col = "Poverty headcount ratio at $1.90 a day (2011 PPP) (% of population)"
    if lit_col in merged.columns and pov_col in merged.columns:
        scatter_df = merged[["Country Name", "Country Code", "Year", "Sex", lit_col, pov_col, "Development_Score"]].dropna().copy()
        if not scatter_df.empty:
            scatter_df["Bubble_Size"] = pd.to_numeric(scatter_df["Development_Score"], errors="coerce").fillna(1).clip(lower=1)
            fig = px.scatter(
                scatter_df,
                x=lit_col,
                y=pov_col,
                color="Sex",
                size="Bubble_Size",
                hover_name="Country Name",
                title="Literacy vs Poverty",
            )
            st.plotly_chart(fig, use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    if "Development_Score" in merged.columns:
        trend_df = merged[["Country Name", "Year", "Development_Score"]].dropna()
        if not trend_df.empty:
            fig = px.line(
                trend_df.sort_values("Year"),
                x="Year",
                y="Development_Score",
                color="Country Name",
                markers=True,
                title="Development Score Trend",
            )
            st.plotly_chart(fig, use_container_width=True)

with c4:
    compare_cols = [
        c for c in [
            "Adult literacy rate, population 15+ years, both sexes (%)",
            "Adjusted net enrolment rate, primary, both sexes (%)",
            "External debt stocks (% of GNI)",
            "Gini index (World Bank estimate)",
            "Poverty headcount ratio at $1.90 a day (2011 PPP) (% of population)",
        ] if c in merged.columns
    ]
    if compare_cols:
        avg_df = merged.groupby("Country Name")[compare_cols].mean(numeric_only=True)
        if not avg_df.empty:
            fig = px.imshow(avg_df.T, aspect="auto", title="Indicator Comparison Across Active Countries", text_auto=True)
            st.plotly_chart(fig, use_container_width=True)

st.markdown("---")
st.subheader("Active Row Details")
show_cols = [c for c in [
    "Country Name", "Country Code", "Year", "Sex", "Development_Score",
    "Adult literacy rate, population 15+ years, both sexes (%)",
    "Adjusted net enrolment rate, primary, both sexes (%)",
    "External debt stocks (% of GNI)",
    "External debt stocks, total (DOD, current US$)",
    "Gini index (World Bank estimate)",
    "Income share held by lowest 20%",
    "Poverty headcount ratio at $1.90 a day (2011 PPP) (% of population)"
] if c in merged.columns]
st.dataframe(merged[show_cols], use_container_width=True)
