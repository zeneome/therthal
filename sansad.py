import streamlit as st
import pandas as pd
import plotly.express as px
import os
from typing import Dict, Any

# SVG icon: white-filled printer icon used as the browser tab favicon.
PAGE_ICON_SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" enable-background="new 0 0 24 24" '
    'height="24px" viewBox="0 0 24 24" width="24px" fill="#FFFFFF">'
    '<g><rect fill="none" height="24" width="24" y="0"/></g>'
    '<g><path d="M19,5H5C2.79,5,1,6.79,1,9v5c0,2.21,1.79,4,4,4h2v1h10v-1h2'
    'c2.21,0,4-1.79,4-4V9C23,6.79,21.21,5,19,5z M21,14c0,1.1-0.9,2-2,2H5'
    'c-1.1,0-2-0.9-2-2V9c0-1.1,0.9-2,2-2h14c1.1,0,2,0.9,2,2V14z"/></g></svg>'
)

# Page configuration: must be the very first Streamlit call in the script.
st.set_page_config(
    page_title="sansad",
    page_icon=PAGE_ICON_SVG,
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Party color map: each Indian political party mapped to its brand hex color.
PARTY_COLORS: Dict[str, str] = {
    "BJP": "#FF9933", "INC": "#19AAED", "AITC": "#20C646", "CPI(M)": "#FF0000",
    "CPI": "#DE2D35", "SP": "#228B22", "AAP": "#006699", "YSRCP": "#1569C7",
    "TDP": "#FFFF00", "DMK": "#FF0000", "ADMK": "#008000", "SHS": "#F37020",
    "SHSUBT": "#F37020", "RJD": "#008000", "JD(U)": "#006400", "JD(S)": "#008000",
    "NCP": "#00008B", "NCPSP": "#00008B", "BSP": "#0000FF", "BJD": "#006400",
    "BRS": "#FF69B4", "JMM": "#008000", "IUML": "#006400", "AIMIM": "#004400",
    "LJPR": "#0000FF", "RLD": "#008000", "ADAL": "#FFFF00", "JSP": "#FF0000",
    "VBA": "#0000FF", "IND": "#C0C0C0", "NOTA": "#808080"
}

# Available election years: order determines tab sequence in the top navigation bar.
AVAILABLE_YEARS =["2024", "2019", "2014"]


def get_contrast_color(hex_color: str) -> str:
    # Contrast text color: picks black or white based on background luminance.
    hex_color = hex_color.lstrip('#')
    if len(hex_color) != 6:
        return "black"

    # RGB decomposition: isolates color channels from the hex string.
    r, g, b = int(hex_color[0:2], 16), int(hex_color[2:4], 16), int(hex_color[4:6], 16)

    # Perceived luminance: calculates brightness using ITU-R BT.601 standard weighting.
    luminance = (0.299 * r + 0.587 * g + 0.114 * b) / 255
    return "black" if luminance > 0.5 else "white"


def format_indian_style(n: Any) -> str:
    # Indian number format: groups digits as 2,2,...,3 from the right.
    try:
        n = int(n)
    except (ValueError, TypeError):
        return str(n)

    s = str(n)
    if len(s) <= 3:
        return s

    # Chunking logic isolates the last three digits and formats the rest in pairs.
    last_three = s[-3:]
    other_digits = s[:-3]
    formatted_other = ""

    while other_digits:
        if len(other_digits) > 2:
            formatted_other = "," + other_digits[-2:] + formatted_other
            other_digits = other_digits[:-2]
        else:
            formatted_other = other_digits + formatted_other
            other_digits = ""

    return formatted_other + "," + last_three


@st.cache_data(show_spinner=False)
def load_election_data(year: str) -> pd.DataFrame:
    # Cached CSV loader reads each year's file once and reuses across reruns.
    file_path = os.path.join("data", "sansad", f"{year}.csv")

    if not os.path.exists(file_path):
        return pd.DataFrame()

    try:
        df = pd.read_csv(file_path)

        # Numeric columns list isolates columns that need arithmetic operations.
        numeric_cols =[
            "total_votes", "valid_votes", "general", "postal", "electors",
            "votes", "votes/electors", "votes/valid_votes"
        ]

        for col in numeric_cols:
            if col in df.columns:
                df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

        # String sanitization standardizes text columns for reliable grouping and display.
        df["state"] = df["state"].astype(str)
        df["constituency"] = df["constituency"].astype(str)
        df["party"] = df["party"].fillna("IND").astype(str)
        df["candidate"] = df["candidate"].fillna("Unknown").astype(str)
        df["gender"] = df["gender"].fillna("").astype(str)

        return df
    except Exception:
        return pd.DataFrame()


def render_national_view(df: pd.DataFrame, year: str) -> None:
    # National overview renders a stacked horizontal bar chart of vote share across states.
    st.info(f"{year} Parties Performance Across States")
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # State-level aggregation computes denominators needed for percentage vote shares.
    total_seats = df.groupby("state")["constituency"].nunique().rename("total_seats")
    state_votes = df.groupby("state")["votes"].sum().rename("state_votes_sum")
    party_stats = df.groupby(["state", "party"])["votes"].sum().reset_index(name="party_votes")

    # Winner identification determines the winning party for each constituency.
    winners = df.sort_values(["state", "constituency", "votes"], ascending=[True, True, False])
    winners = winners.drop_duplicates(["state", "constituency"])
    seats_won = winners.groupby(["state", "party"]).size().rename("won")

    # Data joining merges raw votes, total seats, and won counts into one mapping.
    agg_df = party_stats.merge(seats_won, on=["state", "party"], how="left").fillna({"won": 0})
    agg_df = agg_df.merge(total_seats, on="state").merge(state_votes, on="state")

    # Computed metrics generates display-ready strings and ratio calculations.
    agg_df["vote_share"] = ((agg_df["party_votes"] / agg_df["state_votes_sum"]) * 100).round(2)
    agg_df["constituencies"] = (
        agg_df["won"].astype(int).astype(str) + "|" + agg_df["total_seats"].astype(str)
    )
    agg_df["formatted_votes"] = agg_df["party_votes"].apply(format_indian_style)

    # Visual sorting positions the dominant party first to correctly anchor text labels.
    agg_df = agg_df.sort_values(["state", "won", "party_votes"], ascending=[True, False, False])
    top_party_idx = agg_df.groupby("state").head(1).index
    agg_df["top_party_label"] = ""
    agg_df.loc[top_party_idx, "top_party_label"] = agg_df.loc[top_party_idx, "party"]

    # Chart setup configures the Plotly component layout and specific custom payload variables.
    sorted_states = sorted(agg_df["state"].unique(), reverse=True)
    custom_data_cols =["party", "constituencies", "formatted_votes", "vote_share"]

    fig_state = px.bar(
        agg_df, x="vote_share", y="state", color="party", orientation="h",
        text="top_party_label", color_discrete_map=PARTY_COLORS, template="plotly_white",
        category_orders={"state": sorted_states},
        labels={"party": "Party", "vote_share": "Vote Share (%)"},
        custom_data=custom_data_cols
    )

    # Hover formatting builds the HTML popup template attached to each bar segment.
    hover_template_state = (
        "Party=%{customdata[0]}<br>"
        "Constituencies=%{customdata[1]}<br>"
        "Party Votes=%{customdata[2]}<br>"
        "Vote Share=%{customdata[3]:.2f}<extra></extra>"
    )

    # Layout application scales chart height dynamically based on state count.
    fig_state.update_layout(
        barmode="stack", height=max(600, len(sorted_states) * 35),
        xaxis_title=None, yaxis_title=None,
        yaxis={"autorange": "reversed"}, showlegend=False,
        margin=dict(l=0, r=0, t=50, b=0)
    )

    # Specific trace styling forces inner text contrast based on party color backgrounds.
    fig_state.update_traces(
        textposition="inside", insidetextanchor="start", marker_line_width=0,
        hovertemplate=hover_template_state
    )
    fig_state.for_each_trace(lambda t: t.update(
        insidetextfont_color=get_contrast_color(PARTY_COLORS.get(t.name, "#808080"))
    ))

    st.plotly_chart(fig_state, width="stretch")
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # National party table compiles a summarized view of all political entities.
    st.info(f"{year} Each Party Performance")
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # Baseline counts map total candidates contested and those who won per party.
    contested_counts = df.groupby("party").size().rename("con_contested")
    won_counts = winners.groupby("party").size().rename("con_won")

    # Runner-up count isolates the candidate finishing exactly second in every constituency.
    df_sorted = df.sort_values(["state", "constituency", "votes"], ascending=[True, True, False])
    runners_up_df = df_sorted.groupby(["state", "constituency"]).nth(1).reset_index()
    runner_up_counts = runners_up_df.groupby("party").size().rename("runner_up")

    # Demographic counting safely isolates female candidates regardless of source text casing.
    if "gender" in df.columns:
        is_female = df["gender"].astype(str).str.strip().str.upper().isin(["F", "FEMALE"])
        women_counts = df[is_female].groupby("party").size().rename("women_count")
    else:
        women_counts = pd.Series(dtype=int)

    # Final table assembly progressively joins series data into the main DataFrame.
    national_perf = df.groupby("party")["votes"].sum().reset_index(name="party_votes")
    national_perf = national_perf.merge(contested_counts, on="party", how="left")
    national_perf = national_perf.merge(won_counts, on="party", how="left").fillna({"con_won": 0})
    national_perf = national_perf.merge(runner_up_counts, on="party", how="left").fillna({"runner_up": 0})
    national_perf = national_perf.merge(women_counts, on="party", how="left").fillna({"women_count": 0})

    int_cols =["con_contested", "con_won", "runner_up", "women_count"]
    for c in int_cols:
        national_perf[c] = national_perf[c].astype(int)

    # Ratio generation calculates meaningful metrics useful for party efficiency review.
    total_national_votes = national_perf["party_votes"].sum()
    national_perf["vote_share"] = (national_perf["party_votes"] / total_national_votes * 100).round(2)
    national_perf["vote_share_c"] = (national_perf["con_won"] / national_perf["con_contested"] * 100).round(2)
    national_perf["women_p"] = (national_perf["women_count"] / national_perf["con_contested"] * 100).round(2)

    cols_order =[
        "party", "con_contested", "con_won", "party_votes",
        "vote_share", "vote_share_c", "runner_up", "women_p"
    ]
    df_display = national_perf[cols_order].sort_values(
        by=["con_won", "party_votes"], ascending=False
    )

    st.dataframe(df_display, width="stretch", hide_index=True)


def render_state_view(df: pd.DataFrame, year: str, state: str) -> None:
    # State detail view renders a stacked horizontal bar for constituencies.
    state_df = df[df["state"] == state].copy()

    if state_df.empty:
        st.error("error: no data available for selected state")
        return

    def process_constituency(group: pd.DataFrame) -> pd.DataFrame:
        # Constituency normalization accurately computes the denominator for vote share.
        group = group.sort_values("votes", ascending=False)
        total_valid = (
            group["valid_votes"].iloc[0]
            if ("valid_votes" in group.columns and group["valid_votes"].iloc[0] > 0)
            else group["votes"].sum()
        )
        group["vote_share"] = (group["votes"] / total_valid * 100).round(2) if total_valid > 0 else 0
        return group

    # Group flattening executes normalization over each constituency.
    processed_df = (
        state_df.groupby("constituency", group_keys=True)
        .apply(process_constituency, include_groups=False)
        .reset_index(level=0)
    )

    # Text labeling flags the highest vote getter per row with their actual candidate name.
    winners_idx = processed_df.groupby("constituency")["votes"].idxmax()
    processed_df["winner_label"] = ""
    processed_df.loc[winners_idx, "winner_label"] = processed_df.loc[winners_idx, "candidate"]
    processed_df["formatted_votes"] = processed_df["votes"].apply(format_indian_style)

    st.info(f"{year} {state} General Election Result")
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    sorted_pc_list = sorted(processed_df["constituency"].unique(), reverse=True)
    custom_data_cols_state =["party", "constituency", "candidate", "vote_share", "formatted_votes"]

    fig = px.bar(
        processed_df, x="votes", y="constituency", color="party", orientation="h",
        text="winner_label", color_discrete_map=PARTY_COLORS, template="plotly_white",
        category_orders={"constituency": sorted_pc_list},
        labels={"party": "Party", "vote_share": "Vote Share"},
        custom_data=custom_data_cols_state
    )

    # Local hover template formats tooltip structure containing candidate-level details.
    hover_template_state_detail = (
        "Constituency=%{customdata[1]}<br>"
        "Party=%{customdata[0]}<br>"
        "Candidate=%{customdata[2]}<br>"
        "Votes=%{customdata[4]}<br>"
        "Vote Share=%{customdata[3]:.2f}<extra></extra>"
    )

    fig.update_layout(
        barmode="stack", barnorm="percent",
        height=max(500, len(sorted_pc_list) * 35),
        xaxis_title=None, yaxis_title=None,
        yaxis={"autorange": "reversed"},
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        margin=dict(l=0, r=0, t=50, b=0)
    )

    # Trace finishing cleans up label borders and applies correct hover mechanism.
    fig.update_traces(
        textposition="inside", insidetextanchor="start", marker_line_width=0,
        hovertemplate=hover_template_state_detail
    )
    fig.for_each_trace(lambda t: t.update(
        insidetextfont_color=get_contrast_color(PARTY_COLORS.get(t.name, "#808080"))
    ))

    st.plotly_chart(fig, width="stretch")
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # Winning candidate summary provides a flat tabular list of every victorious candidate.
    winners_display = processed_df.loc[winners_idx].sort_values("constituency")
    cols_to_show =[
        "constituency", "candidate", "gender", "age", "category", "party",
        "general", "postal", "votes", "vote_share", "votes/electors", "electors"
    ]
    existing_show_cols =[c for c in cols_to_show if c in winners_display.columns]
    st.dataframe(winners_display[existing_show_cols], width="stretch", hide_index=True)


def render_state_selector(df: pd.DataFrame) -> str:
    # State selection dropdown renders a clean selectbox at the top of the content area.
    state_key = "selected_state"

    if state_key not in st.session_state:
        st.session_state[state_key] = "India"

    # Valid options generator strips NaN values and creates an alphabetical list of states.
    state_list = sorted([
        s for s in df["state"].unique()
        if pd.notna(s) and str(s).lower() != "nan"
    ])
    state_options = ["India"] + state_list

    # Active value validation resets to "India" if the selected state does not exist in this year.
    if st.session_state[state_key] not in state_options:
        st.session_state[state_key] = "India"

    # Actual visual rendering: standard selectbox without an explicit title label.
    chosen = st.selectbox(
        label=" ",
        placeholder="",
        options=state_options,
        index=state_options.index(st.session_state[state_key]),
        label_visibility="collapsed"
    )

    # Instant responsiveness captures change and forces an execution cycle update.
    if chosen is not None and chosen != st.session_state[state_key]:
        st.session_state[state_key] = chosen
        st.rerun()

    return st.session_state[state_key]


def make_year_page(year: str):
    # Page factory closure locks down the year variable per generated route scope.
    def page_fn() -> None:
        df = load_election_data(year)

        if df.empty:
            st.error(f"error: data file for {year} not found in data/sansad/")
            return

        # Filter trigger drops the selectbox into the standard document flow.
        selected_state = render_state_selector(df)

        # View branching routes the DataFrame to the correct aggregate or detailed visual layer.
        if selected_state == "India":
            render_national_view(df, year)
        else:
            render_state_view(df, year, selected_state)

    return page_fn


def main() -> None:
    # App routing framework bridges generated dynamic pages to the native top navigation bar.
    year_pages =[
        st.Page(make_year_page(year), title=year, url_path=year)
        for year in AVAILABLE_YEARS
    ]

    current_page = st.navigation(year_pages, position="top")
    current_page.run()


if __name__ == "__main__":
    main()
