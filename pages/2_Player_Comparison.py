import streamlit as st
import pandas as pd
from fetch_players import find_player, calculate_player_rating, get_fixtures
from predict_match import get_fpl_data

st.set_page_config(page_title="Player Comparison", page_icon="⚖️", layout="wide")
st.title("⚖️ Player Comparison")
st.markdown("*Compare two players head to head*")
st.divider()

data = get_fpl_data()
teams = {team["id"]: team["name"] for team in data["teams"]}
positions = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

col1, col2 = st.columns(2)
with col1:
    name_a = st.text_input("Player 1", placeholder="e.g. Salah")
with col2:
    name_b = st.text_input("Player 2", placeholder="e.g. Palmer")

if not name_a or not name_b:
    st.info("Enter both player names to compare.")
    st.stop()

results_a = find_player(name_a)
results_b = find_player(name_b)

if results_a is None or len(results_a) == 0:
    st.error(f"Could not find '{name_a}'")
    st.stop()

if results_b is None or len(results_b) == 0:
    st.error(f"Could not find '{name_b}'")
    st.stop()

player_a = results_a.iloc[0]
player_b = results_b.iloc[0]

with st.spinner("Calculating ratings..."):
    fixtures_df = get_fixtures()
    rating_a = calculate_player_rating(player_a, fixtures_df)
    rating_b = calculate_player_rating(player_b, fixtures_df)

if rating_a is None or rating_b is None:
    st.warning("Not enough data for one or both players.")
    st.stop()

st.divider()

col1, col2 = st.columns(2)

with col1:
    st.subheader(f"🔵 {player_a['web_name']}")
    st.write(f"**Team:** {teams[player_a['team']]}")
    st.write(f"**Position:** {positions[player_a['element_type']]}")
    st.write(f"**Price:** £{player_a['now_cost'] / 10}m")
    st.metric("⭐ Final Rating", f"{rating_a['total_rating']:.1f}/10")
    st.metric("Recommendation", rating_a['recommendation'])
    st.metric("Risk", rating_a['risk_flag'])

with col2:
    st.subheader(f"🔴 {player_b['web_name']}")
    st.write(f"**Team:** {teams[player_b['team']]}")
    st.write(f"**Position:** {positions[player_b['element_type']]}")
    st.write(f"**Price:** £{player_b['now_cost'] / 10}m")
    st.metric("⭐ Final Rating", f"{rating_b['total_rating']:.1f}/10")
    st.metric("Recommendation", rating_b['recommendation'])
    st.metric("Risk", rating_b['risk_flag'])

st.divider()
st.subheader("📊 Score Breakdown")

comparison_df = pd.DataFrame({
    "Component": ["Form", "Consistency", "Fixtures", "Availability", "Final Rating", "Value Score"],
    player_a["web_name"]: [
        rating_a["form_score"],
        rating_a["consistency_score"],
        rating_a["fixture_score"],
        rating_a["availability_score"],
        rating_a["total_rating"],
        rating_a["value_score"]
    ],
    player_b["web_name"]: [
        rating_b["form_score"],
        rating_b["consistency_score"],
        rating_b["fixture_score"],
        rating_b["availability_score"],
        rating_b["total_rating"],
        rating_b["value_score"]
    ]
})

st.dataframe(comparison_df, use_container_width=True, hide_index=True)

if player_a["element_type"] != player_b["element_type"]:
    st.warning("⚠️ These players play different positions. Scores are calculated relative to position averages so direct comparison should be taken with caution.")

st.divider()
st.subheader("🏆 Verdict")

if rating_a["total_rating"] > rating_b["total_rating"]:
    winner = player_a["web_name"]
    margin = round(rating_a["total_rating"] - rating_b["total_rating"], 2)
elif rating_b["total_rating"] > rating_a["total_rating"]:
    winner = player_b["web_name"]
    margin = round(rating_b["total_rating"] - rating_a["total_rating"], 2)
else:
    winner = None

if winner:
    st.success(f"✅ **{winner}** rates higher by {margin} points based on current form, fixtures and availability.")
else:
    st.info("Both players are rated equally right now.")