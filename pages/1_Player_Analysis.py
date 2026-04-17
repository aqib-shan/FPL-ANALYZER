import streamlit as st
from fetch_players import (
    find_player,
    get_player_history,
    calculate_form_score,
    calculate_consistency_score,
    calculate_fixture_score,
    calculate_availability_score,
    calculate_player_rating
)
from predict_match import get_fpl_data, get_current_season_stats, get_gameweek_predictions

st.set_page_config(page_title="Player Analysis", page_icon="🔍", layout="wide")
st.title("🔍 Player Analysis")
st.markdown("*Search any Premier League player for a full rating breakdown*")
st.divider()

from fetch_players import find_player, get_player_history, calculate_form_score, calculate_consistency_score, calculate_fixture_score, calculate_availability_score, calculate_player_rating, get_fixtures

search_name = st.text_input("Enter player name", placeholder="e.g. Salah, Haaland, Palmer")

if not search_name:
    st.info("Type a player name above to get started.")
    st.stop()

results = find_player(search_name)

if results is None or len(results) == 0:
    st.error(f"No player found matching '{search_name}'. Try a surname or short name.")
    st.stop()

player_row = results.iloc[0]

data = get_fpl_data()
teams = {team["id"]: team["name"] for team in data["teams"]}
positions = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

col1, col2, col3, col4 = st.columns(4)
col1.metric("Player", player_row["web_name"])
col2.metric("Team", teams[player_row["team"]])
col3.metric("Position", positions[player_row["element_type"]])
col4.metric("Price", f"£{player_row['now_cost'] / 10}m")

st.divider()
st.subheader("📊 Full Rating Breakdown")

with st.spinner("Calculating rating..."):
    fixtures_df = get_fixtures()
    rating_result = calculate_player_rating(player_row, fixtures_df)

if rating_result is None:
    st.warning("Not enough data to rate this player yet.")
    st.stop()

col1, col2, col3, col4, col5 = st.columns(5)
col1.metric("Form", f"{rating_result['form_score']:.1f}/10")
col2.metric("Consistency", f"{rating_result['consistency_score']:.1f}/10")
col3.metric("Fixtures", f"{rating_result['fixture_score']:.1f}/10")
col4.metric("Availability", f"{rating_result['availability_score']:.1f}/10")
col5.metric("⭐ Final Rating", f"{rating_result['total_rating']:.1f}/10")

st.divider()
st.subheader("💡 Recommendation")

col1, col2, col3 = st.columns(3)
col1.metric("Action", rating_result["recommendation"])
col2.metric("Risk", rating_result["risk_flag"])
col3.metric("Value Score", f"{rating_result['value_score']:.2f}")

if rating_result["warnings"]:
    st.divider()
    st.subheader("⚠️ Warnings")
    for w in rating_result["warnings"]:
        st.warning(w)

st.divider()
st.subheader("📅 Upcoming Fixtures")

if rating_result["fixture_details"]:
    teams_by_id = {team["id"]: team["name"] for team in data["teams"]}
    
    fixture_rows = []
    for f in rating_result["fixture_details"]:
        fixture_rows.append({
            "Opponent": teams_by_id.get(f["opponent_id"], "Unknown"),
            "Venue": "Home" if f["is_home"] else "Away",
            "Official FDR": f["official_fdr"],
            "Custom FDR": f["custom_fdr"]
        })
    
    import pandas as pd
    fixtures_display = pd.DataFrame(fixture_rows)
    st.dataframe(fixtures_display, use_container_width=True, hide_index=True)
else:
    st.info("No upcoming fixtures found.")

st.divider()
st.subheader("📈 Last 10 Gameweeks")

history = get_player_history(player_row["id"])

if len(history) > 0:
    st.dataframe(history, use_container_width=True, hide_index=True)
else:
    st.info("No recent history available.")