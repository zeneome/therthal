# Module imports.
import streamlit as st
import pandas as pd
import plotly.express as px
import os
import base64
from typing import Union

# Election year registry.
ELECTION_YEARS =["2026", "2021", "2016", "2011", "2006", "2001", "1996", "1991", "1989", "1984", "1980", "1977", "1971", "1967"]

# Dynamic aggregate label.
ALL_LABEL = f"{min(ELECTION_YEARS)}-{max(ELECTION_YEARS)}"

# Complete navigation list.
YEARS = [ALL_LABEL] + ELECTION_YEARS

# Party color registry.
PARTY_COLOR_MAP = {
    'ADMK': 'green',
    'BJP': 'orange',
    'DMK': 'red',
    'VCK': 'blue',
    'PMK': 'yellow',
    'ADK': 'green'
}

# Columns to suppress from display.
COLS_TO_EXCLUDE =["total_votes", "general", "postal"]

# Standard hover tooltip template.
HOVER_TEMPLATE = (
    "Party=%{customdata[0]}<br>"
    "Constituencies=%{customdata[1]}<br>"
    "Votes=%{customdata[2]}<br>"
    "Vote Share=%{customdata[3]:.2f}<extra></extra>"
)

# SVG to data URI converter.
def get_svg_as_data_uri(svg_content: str) -> str:
    b64 = base64.b64encode(svg_content.encode()).decode()
    return f"data:image/svg+xml;base64,{b64}"

# DataFrame cleaner.
def clean_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    # Party name normalization.
    if 'party' in df.columns:
        df['party'] = df['party'].replace({'AIADMK': 'ADMK'})

    # Numeric column casting.
    numeric_cols =['votes_p', 'poll_p', 'votes', 'valid_votes', 'electors']
    for col in numeric_cols:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    return df

# Cached data loader.
@st.cache_data
def load_and_clean_data(file_path: str) -> pd.DataFrame:
    df = pd.read_csv(file_path)
    return clean_dataframe(df)

# Indian number formatter.
def format_indian_style(number: Union[int, float]) -> str:
    # NaN guard.
    if pd.isna(number):
        return ""

    # Integer conversion.
    number = int(number)
    s = str(number)

    # Small number fast return.
    if len(s) <= 3:
        return s

    # Initial triplet extraction.
    last_three = s[-3:]

    # Remaining prefix preparation.
    remaining = s[:-3]
    parts =[]

    # Pairwise grouping loop.
    while remaining:
        if len(remaining) <= 2:
            parts.append(remaining)
            remaining = ""
        else:
            parts.append(remaining[-2:])
            remaining = remaining[:-2]

    # Chunk reversal.
    parts.reverse()

    # Formatted string assembly.
    return ','.join(parts) + ',' + last_three

# All-years view renderer.
def render_all_years() -> None:
    # Historical scope notice.
    st.info(f"{ALL_LABEL} TamilNadu State Assembly Result")

    # Multi-year data collector.
    all_dfs =[]
    for yr in ELECTION_YEARS:
        f_path = f"data/assembly/tn/{yr}.csv"
        if os.path.exists(f_path):
            # DataFrame cloning.
            temp_df = load_and_clean_data(f_path).copy()
            temp_df['year'] = str(yr)
            all_dfs.append(temp_df)

    # Missing data failsafe.
    if not all_dfs:
        st.warning("warning: no data found in data/assembly/tn directory")
        return

    # Full dataset combination.
    combined_df = pd.concat(all_dfs, ignore_index=True)

    # Party vote aggregation.
    vote_summary = combined_df.groupby(['year', 'party'])['votes'].sum().reset_index(name='Total_Votes')

    # Contested seat counter.
    contested_summary = combined_df.dropna(subset=['party']).groupby(['year', 'party']
    )['constituency_no'].nunique().reset_index(name='Contested')

    # Annual vote state totals.
    state_total_votes = combined_df.groupby('year')['votes'].sum().reset_index(name='State_Total_Votes')

    # Winner identification per constituency per year.
    idx_winners = combined_df.groupby(['year', 'constituency_no'])['votes'].idxmax()
    winners_all = combined_df.loc[idx_winners].sort_values(by=['year', 'constituency_no'], ascending=[False, True])

    # Seat tally per party per year.
    perf_df = winners_all.groupby(['year', 'party']).size().reset_index(name='Constituencies_Won')

    # Summary metric merging.
    perf_df = perf_df.merge(vote_summary, on=['year', 'party'], how='left')
    perf_df = perf_df.merge(contested_summary, on=['year', 'party'], how='left')
    perf_df = perf_df.merge(state_total_votes, on='year', how='left')

    # Historical vote share calculation.
    perf_df['Vote_Share'] = (perf_df['Total_Votes'] / perf_df['State_Total_Votes']) * 100

    # Chart field preparation.
    perf_df['Constituencies'] = perf_df['Constituencies_Won']
    perf_df['Contested_Display'] = (
        perf_df['Constituencies_Won'].astype(str) + '|' +
        perf_df['Contested'].fillna(0).astype(int).astype(str)
    )
    perf_df['Votes_Formatted'] = perf_df['Total_Votes'].apply(format_indian_style)

    # Historical stacked bar construction.
    fig = px.bar(
        perf_df,
        x='Constituencies',
        y='year',
        color='party',
        color_discrete_map=PARTY_COLOR_MAP,
        labels={'party': 'Party', 'year': 'Year'},
        barmode='stack',
        orientation='h',
        text='Constituencies',
        custom_data=['party', 'Contested_Display', 'Votes_Formatted', 'Vote_Share']
    )

    # Chart trace configuration.
    fig.update_traces(
        textposition='inside',
        hovertemplate=HOVER_TEMPLATE
    )

    # Chart layout configuration.
    fig.update_layout(
        yaxis_type='category',
        yaxis={'categoryorder': 'category descending'},
        height=700,
        legend_title_text='Party'
    )

    # Historical chart output.
    st.plotly_chart(fig, width='stretch')

    # Spacing block.
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # Display column list.
    winners_all_display = winners_all.copy()
    display_cols =[
        'year', 'constituency_no', 'constituency', 'candidate',
        'gender', 'party', 'votes', 'votes_p',
        'valid_votes', 'electors', 'poll_p'
    ]
    final_cols =[c for c in display_cols if c in winners_all_display.columns and c not in COLS_TO_EXCLUDE]

    # Header abbreviation.
    if 'constituency_no' in final_cols:
        winners_all_display = winners_all_display.rename(columns={'constituency_no': 'con_no'})
        final_cols =['con_no' if col == 'constituency_no' else col for col in final_cols]

    # Historical winners table output.
    st.dataframe(winners_all_display[final_cols], width='stretch', hide_index=True)

# Single-year view renderer.
def render_single_year(selected_year: str) -> None:
    # Year-specific file path.
    file_path = f"data/assembly/tn/{selected_year}.csv"

    # File validation and load.
    if not os.path.exists(file_path):
        st.warning(f"warning: data file not found for the year {selected_year}")
        return

    df = load_and_clean_data(file_path).copy()

    # Election year header.
    st.info(f"{selected_year} TamilNadu State Assembly Result")

    # Spacing block.
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # Winner identification for single year.
    idx_winners = df.groupby('constituency_no')['votes'].idxmax()
    df_winners = df.loc[idx_winners].sort_values(by='constituency_no')

    # Statewide vote total.
    state_total_votes_yr = df['votes'].sum()

    # Party participation summary.
    party_summary_yr = df.groupby('party').agg(
        Total_Votes=('votes', 'sum'),
        Contested=('constituency_no', 'nunique')
    ).reset_index()

    # Winning seat counts.
    party_wins = df_winners['party'].value_counts().reset_index()
    party_wins.columns = ['party', 'Constituencies_Won']

    # Single-year data merging.
    party_wins = party_wins.merge(party_summary_yr, on='party', how='left')
    party_wins['Vote_Share'] = (party_wins['Total_Votes'] / state_total_votes_yr) * 100

    # Chart display string preparation.
    party_wins['Constituencies'] = party_wins['Constituencies_Won']
    party_wins['Contested_Display'] = (
        party_wins['Constituencies_Won'].astype(str) + '|' +
        party_wins['Contested'].fillna(0).astype(int).astype(str)
    )
    party_wins['Votes_Formatted'] = party_wins['Total_Votes'].apply(format_indian_style)

    # Single-year seat bar chart.
    fig = px.bar(
        party_wins,
        x='Constituencies',
        y='party',
        color='party',
        orientation='h',
        text='Constituencies',
        color_discrete_map=PARTY_COLOR_MAP,
        labels={'party': 'Party', 'Constituencies': 'Constituencies'},
        custom_data=['party', 'Contested_Display', 'Votes_Formatted', 'Vote_Share']
    )

    # Seat chart layout and trace update.
    fig.update_layout(yaxis={'categoryorder': 'total ascending'})
    fig.update_traces(hovertemplate=HOVER_TEMPLATE)

    # Seat chart output.
    st.plotly_chart(fig, width='stretch')

    # Spacing block.
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # Winners table preparation.
    df_winners_filtered = df_winners.drop(columns=[c for c in COLS_TO_EXCLUDE if c in df_winners.columns])
    df_winners_filtered = df_winners_filtered.rename(columns={'constituency_no': 'con_no'})

    # Winners table output.
    st.dataframe(df_winners_filtered, width='stretch', hide_index=True)

    # Spacing block.
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # Party performance section header.
    st.info(f"{selected_year} Each Party Performance")

    # Spacing block.
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # Vote share DataFrame clone.
    party_vs_df = party_summary_yr.copy()

    # All-party win counts.
    all_wins = df_winners['party'].value_counts().reset_index()
    all_wins.columns =['party', 'Constituencies_Won']

    # Vote share table merging.
    party_vs_df = party_vs_df.merge(all_wins, on='party', how='left')
    party_vs_df['Constituencies_Won'] = party_vs_df['Constituencies_Won'].fillna(0)

    # Percentage vote share.
    party_vs_df['Vote_Share'] = (party_vs_df['Total_Votes'] / state_total_votes_yr) * 100

    # Display string generation.
    party_vs_df['Contested_Display'] = (
        party_vs_df['Constituencies_Won'].astype(int).astype(str) + '|' +
        party_vs_df['Contested'].fillna(0).astype(int).astype(str)
    )
    party_vs_df['Votes_Formatted'] = party_vs_df['Total_Votes'].apply(format_indian_style)

    # Descending vote share ordering.
    party_vs_df = party_vs_df.sort_values('Total_Votes', ascending=False).reset_index(drop=True)

    # Selective party label array.
    party_vs_df['Display_Text'] = [
        row['party'] if idx < 5 else "" for idx, row in party_vs_df.iterrows()
    ]

    # Single-bar axis constant.
    party_vs_df['Single_Bar'] = ' '

    # Single horizontal stacked bar chart.
    fig_vs = px.bar(
        party_vs_df,
        x='Vote_Share',
        y='Single_Bar',
        color='party',
        color_discrete_map=PARTY_COLOR_MAP,
        labels={'party': 'Party', 'Vote_Share': 'Vote Share', 'Single_Bar': 'Party'},
        barmode='stack',
        orientation='h',
        text='Display_Text',
        custom_data=['party', 'Contested_Display', 'Votes_Formatted', 'Vote_Share']
    )

    # Stacked bar trace configuration.
    fig_vs.update_traces(
        textposition='inside',
        hovertemplate=HOVER_TEMPLATE,
        insidetextanchor='middle'
    )

    # Stacked bar layout configuration.
    fig_vs.update_layout(
        xaxis_title='Vote Share',
        yaxis_title='Party',
        height=250,
        showlegend=True
    )

    # Vote share chart output.
    st.plotly_chart(fig_vs, width='stretch')

    # Spacing block.
    st.markdown('<div style="height: 20px;"></div>', unsafe_allow_html=True)

    # Runner-up identification.
    df_sorted_ru = df.sort_values(by=['constituency_no', 'votes'], ascending=[True, False])
    df_sorted_ru['rank'] = df_sorted_ru.groupby('constituency_no').cumcount() + 1
    runners = df_sorted_ru[df_sorted_ru['rank'] == 2]
    runner_counts = runners['party'].value_counts().reset_index()
    runner_counts.columns =['party', 'runner_up']

    # Female candidate flag.
    df['is_female'] = df['gender'].astype(str).str.upper().str.strip().isin(['F', 'FEMALE'])

    # Female ratio per party.
    female_counts = df.groupby('party')['is_female'].sum().reset_index(name='female_candidates')
    total_cands = df.groupby('party').size().reset_index(name='total_candidates')
    gender_stats = pd.merge(total_cands, female_counts, on='party')
    gender_stats['women_p'] = (gender_stats['female_candidates'] / gender_stats['total_candidates']) * 100

    # Performance base table.
    perf_table = party_vs_df[['party', 'Contested', 'Constituencies_Won', 'Total_Votes', 'Vote_Share']].copy()
    perf_table = perf_table.rename(columns={
        'Contested': 'con_contested',
        'Constituencies_Won': 'con_won',
        'Total_Votes': 'party_votes',
        'Vote_Share': 'vote_share'
    })

    # Campaign strike rate.
    perf_table['vote_share_c'] = (perf_table['con_won'] / perf_table['con_contested']) * 100
    perf_table['vote_share_c'] = perf_table['vote_share_c'].fillna(0)

    # Extended metric merging.
    perf_table = perf_table.merge(runner_counts, on='party', how='left')
    perf_table['runner_up'] = perf_table['runner_up'].fillna(0).astype(int)
    perf_table = perf_table.merge(gender_stats[['party', 'women_p']], on='party', how='left')
    perf_table['women_p'] = perf_table['women_p'].fillna(0)

    # Decimal cleanup.
    perf_table['vote_share'] = perf_table['vote_share'].round(2)
    perf_table['vote_share_c'] = perf_table['vote_share_c'].round(2)
    perf_table['women_p'] = perf_table['women_p'].round(2)

    # Final sort by vote volume.
    perf_table = perf_table.sort_values('party_votes', ascending=False)

    # Performance table output.
    st.dataframe(perf_table, width='stretch', hide_index=True)

# Page callable factory.
def make_page_callable(yr: str):
    def page():
        try:
            if yr == ALL_LABEL:
                render_all_years()
            else:
                render_single_year(yr)
        except Exception as e:
            # Global error safeguard.
            st.error(f"an error occurred: {e}")
    return page

# Application entry point.
def main() -> None:
    # Page icon definition.
    svg_icon = (
        '<svg xmlns="http://www.w3.org/2000/svg" height="24px" viewBox="0 0 24 24" '
        'width="24px" fill="#FFFFFF"><path d="M0 0h24v24H0V0z" fill="none"/>'
        '<path d="M12 12c2.21 0 4-1.79 4-4s-1.79-4-4-4-4 1.79-4 4 1.79 4 4 4zm0 '
        '2c-2.67 0-8 1.34-8 4v2h16v-2c0-2.66-5.33-4-8-4z"/></svg>'
    )

    # Page configuration.
    st.set_page_config(
        page_title="therthal",
        page_icon=get_svg_as_data_uri(svg_icon),
        layout="wide",
    )

    # Navigation page list construction.
    pages =[
        st.Page(make_page_callable(yr), title=yr, url_path=yr.lower())
        for yr in YEARS
    ]

    # Top navigation setup.
    pg = st.navigation(pages, position="top")

    # Active page execution.
    pg.run()

# Execution guard.
if __name__ == "__main__":
    main()
