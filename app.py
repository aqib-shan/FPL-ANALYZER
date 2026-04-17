import streamlit as st

st.set_page_config(
    page_title="FPL Analyzer",
    page_icon="⚽",
    layout="wide",
    initial_sidebar_state="expanded"
)

from predict_match import get_gameweek_predictions, get_fpl_data, get_current_season_stats
import pandas as pd

st.title("⚽ FPL Analyzer & Match Predictor")
st.markdown("*Your data-driven edge for Fantasy Premier League*")
st.divider()

st.subheader("📊 Live Overview")

try:
    data = get_fpl_data()
    total_players = len(data["elements"])
    current_gw = next(
        gw["id"] for gw in data["events"] if gw["is_current"]
    )
    upcoming_fixtures = sum(
        1 for gw in data["events"] if gw["is_next"]
    )

    col1, col2, col3 = st.columns(3)
    col1.metric("Players Tracked", total_players)
    col2.metric("Current Gameweek", f"GW{current_gw}")
    col3.metric("Next Gameweek", f"GW{current_gw + 1}")

except Exception as e:
    st.warning(f"Could not load live data: {e}")

st.divider()
st.subheader("🌟 Top Point Scorers This Season")

try:
    elements = data["elements"]
    rows = []
    for p in elements:
        rows.append({
            "Name": p["web_name"],
            "Team": p["team"],
            "Position": p["element_type"],
            "Price": p["now_cost"] / 10,
            "Form": p["form"],
            "Points": p["total_points"]
        })

    df = pd.DataFrame(rows)
    df = df.sort_values("Points", ascending=False).head(10)

    pos_map = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
    df["Position"] = df["Position"].map(pos_map)

    st.dataframe(df, use_container_width=True, hide_index=True)

except Exception as e:
    st.warning(f"Could not load player data: {e}")

st.divider()
st.subheader("🏦 Banker of the Week")

try:
    team_stats, completed = get_current_season_stats(data)
    predictions = get_gameweek_predictions(data, team_stats)
    
    if predictions:
        banker = max(predictions, key=lambda x: x["confidence_score"])
        
        if banker["home_win_prob"] > banker["away_win_prob"] and banker["home_win_prob"] > banker["draw_prob"]:
            result = f"{banker['home_team']} Win"
        elif banker["away_win_prob"] > banker["home_win_prob"] and banker["away_win_prob"] > banker["draw_prob"]:
            result = f"{banker['away_team']} Win"
        else:
            result = "Draw"
        
        col1, col2, col3 = st.columns(3)
        col1.metric("Match", f"{banker['home_team']} vs {banker['away_team']}")
        col2.metric("Prediction", result)
        col3.metric("Confidence", banker["confidence"])
        
        st.caption(f"Expected Score: {banker['home_xg']:.1f} - {banker['away_xg']:.1f} | Most Likely Scoreline: {banker['most_likely_scoreline']}")
    else:
        st.info("No predictions available yet for the upcoming gameweek.")

except Exception as e:
    st.warning(f"Could not load predictions: {e}")

st.divider()
st.subheader("📅 Upcoming Fixtures & Predictions")

try:
    if predictions:
        rows = []
        for p in predictions:
            if p["home_win_prob"] > p["away_win_prob"] and p["home_win_prob"] > p["draw_prob"]:
                result = f"{p['home_team']} Win"
            elif p["away_win_prob"] > p["home_win_prob"] and p["away_win_prob"] > p["draw_prob"]:
                result = f"{p['away_team']} Win"
            else:
                result = "Draw"
            
            rows.append({
                "Home": p["home_team"],
                "Away": p["away_team"],
                "Prediction": result,
                "Home Win %": f"{p['home_win_prob']}%",
                "Draw %": f"{p['draw_prob']}%",
                "Away Win %": f"{p['away_win_prob']}%",
                "Confidence": p["confidence"]
            })
        
        fixtures_df = pd.DataFrame(rows)
        st.dataframe(fixtures_df, use_container_width=True, hide_index=True)
    else:
        st.info("Fixtures will appear here when the next gameweek is scheduled.")

except Exception as e:
    st.warning(f"Could not load fixtures: {e}")
