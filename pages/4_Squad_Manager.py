import streamlit as st
import pandas as pd
from fetch_players import find_player, calculate_player_rating, get_fixtures
from predict_match import get_fpl_data
import requests

st.set_page_config(page_title="Squad Manager", page_icon="👥", layout="wide")
st.title("👥 FPL Squad Manager")
st.markdown("*Enter your FPL Team ID to get personalised transfer recommendations*")
st.divider()

team_id = st.number_input("Enter your FPL Team ID", min_value=1, step=1)

if st.button("Load My Squad"):
    with st.spinner("Fetching your squad..."):
        try:
            url = f"https://fantasy.premierleague.com/api/entry/{int(team_id)}/event/{1}/picks/"
            
            data = get_fpl_data()
            
            current_gw = next(gw["id"] for gw in data["events"] if gw["is_current"])
            
            url = f"https://fantasy.premierleague.com/api/entry/{int(team_id)}/event/{current_gw}/picks/"
            response = requests.get(url)
            picks = response.json()
            
            if "picks" not in picks:
                st.error("Could not find that team ID. Please check and try again.")
                st.stop()
            
            player_ids = [p["element"] for p in picks["picks"]]
            st.session_state["squad_ids"] = player_ids
            st.session_state["team_id"] = int(team_id)
            st.success(f"Squad loaded — {len(player_ids)} players found.")
        
        except Exception as e:
            st.error(f"Error loading squad: {e}")


if "squad_ids" not in st.session_state:
    st.info("Enter your Team ID and click Load My Squad.")
    st.stop()

data = get_fpl_data()
fixtures_df = get_fixtures()
elements = {p["id"]: p for p in data["elements"]}
teams = {team["id"]: team["name"] for team in data["teams"]}
positions = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}

st.subheader("📋 Your Current Squad")

squad_rows = []
player_ratings = {}

with st.spinner("Rating your players..."):
    for pid in st.session_state["squad_ids"]:
        if pid not in elements:
            continue
        
        p = elements[pid]
        import pandas as pd
        player_row = pd.Series(p)
        player_row["price"] = p["now_cost"] / 10
        
        rating = calculate_player_rating(player_row, fixtures_df)
        
        if rating:
            player_ratings[pid] = rating
            squad_rows.append({
                "Name": p["web_name"],
                "Team": teams[p["team"]],
                "Position": positions[p["element_type"]],
                "Price": f"£{p['now_cost']/10}m",
                "Rating": rating["total_rating"],
                "Recommendation": rating["recommendation"],
                "Risk": rating["risk_flag"]
            })

squad_df = pd.DataFrame(squad_rows).sort_values("Rating", ascending=False)
st.dataframe(squad_df, use_container_width=True, hide_index=True)

st.divider()
st.subheader("🔄 Transfer Recommendations")

sell_candidates = [
    (pid, r) for pid, r in player_ratings.items()
    if r["recommendation"] in ["SELL", "CONSIDER SELLING"]
]

sell_candidates = sorted(sell_candidates, key=lambda x: x[1]["total_rating"])

if not sell_candidates:
    st.success("✅ Your squad looks strong — no urgent transfers needed right now.")
else:
    all_players = data["elements"]
    
    for pid, rating in sell_candidates:
        player = elements[pid]
        position = player["element_type"]
        budget = player["now_cost"] / 10
        
        st.markdown(f"### ❌ Sell: {player['web_name']} — {rating['recommendation']} (Rating: {rating['total_rating']})")
        
        candidates = [
            p for p in all_players
            if p["element_type"] == position
            and p["now_cost"] / 10 <= budget + 0.5
            and p["id"] != pid
            and p["id"] not in st.session_state["squad_ids"]
        ]
        
        candidate_ratings = []
        for c in candidates[:30]:
            c_row = pd.Series(c)
            c_row["price"] = c["now_cost"] / 10
            c_rating = calculate_player_rating(c_row, fixtures_df)
            if c_rating:
                candidate_ratings.append(c_rating)
        
        candidate_ratings = sorted(candidate_ratings, key=lambda x: x["total_rating"], reverse=True)[:5]
        
        if candidate_ratings:
            rec_rows = [{
                "Name": r["name"],
                "Rating": r["total_rating"],
                "Recommendation": r["recommendation"],
                "Price": f"£{r['price']}m",
                "Value": r["value_score"]
            } for r in candidate_ratings]
            
            st.markdown("**Top Replacements:**")
            st.dataframe(pd.DataFrame(rec_rows), use_container_width=True, hide_index=True)
        else:
            st.info("No affordable replacements found in this position.")
        
        st.divider()

