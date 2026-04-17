import streamlit as st
import pandas as pd
from predict_match import get_fpl_data, get_current_season_stats, get_gameweek_predictions

st.set_page_config(page_title="Match Predictor", page_icon="🎯", layout="wide")
st.title("🎯 Match Predictor")
st.markdown("*Predicted outcomes for every upcoming Premier League fixture*")
st.divider()

with st.spinner("Loading predictions..."):
    data = get_fpl_data()
    team_stats, completed = get_current_season_stats(data)
    predictions = get_gameweek_predictions(data, team_stats)

if not predictions:
    st.info("No upcoming fixtures found.")
    st.stop()

current_gw = next(gw["id"] for gw in data["events"] if gw["is_next"])
st.subheader(f"Gameweek {current_gw} Predictions")

banker = predictions[0]

st.subheader("🏦 Banker of the Week")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Match", f"{banker['home_team']} vs {banker['away_team']}")

if banker["home_win_prob"] > banker["away_win_prob"] and banker["home_win_prob"] > banker["draw_prob"]:
    result = f"{banker['home_team']} Win"
elif banker["away_win_prob"] > banker["home_win_prob"] and banker["away_win_prob"] > banker["draw_prob"]:
    result = f"{banker['away_team']} Win"
else:
    result = "Draw"

col2.metric("Prediction", result)
col3.metric("Confidence", banker["confidence"])
col4.metric("Scoreline", banker["most_likely_scoreline"])

st.divider()

st.subheader("📅 All Fixtures")

rows = []
for p in predictions:
    if p["home_win_prob"] > p["away_win_prob"] and p["home_win_prob"] > p["draw_prob"]:
        result = f"{p['home_team']} Win"
    elif p["away_win_prob"] > p["home_win_prob"] and p["away_win_prob"] > p["draw_prob"]:
        result = f"{p['away_team']} Win"
    else:
        result = "Draw"

    banker_tag = "⭐ BANKER" if p.get("banker") else ""

    rows.append({
        "": banker_tag,
        "Home": p["home_team"],
        "Away": p["away_team"],
        "Prediction": result,
        "Home Win %": f"{p['home_win_prob']}%",
        "Draw %": f"{p['draw_prob']}%",
        "Away Win %": f"{p['away_win_prob']}%",
        "xG": f"{p['home_xg']} - {p['away_xg']}",
        "Scoreline": p["most_likely_scoreline"],
        "Confidence": p["confidence"]
    })

df = pd.DataFrame(rows)
st.dataframe(df, use_container_width=True, hide_index=True)

st.divider()
st.subheader("🔍 Match Details")

for p in predictions:
    with st.expander(f"{p['home_team']} vs {p['away_team']}"):
        col1, col2, col3 = st.columns(3)
        col1.metric("Home xG", p["home_xg"])
        col2.metric("Away xG", p["away_xg"])
        col3.metric("Most Likely Score", p["most_likely_scoreline"])
        
        col4, col5, col6 = st.columns(3)
        col4.metric("Home Win", f"{p['home_win_prob']}%")
        col5.metric("Draw", f"{p['draw_prob']}%")
        col6.metric("Away Win", f"{p['away_win_prob']}%")

