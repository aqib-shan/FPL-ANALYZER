import streamlit as st
import requests
import pandas as pd
import pickle
import os
from predict_match import get_fpl_data, get_current_season_stats, get_gameweek_predictions
from fetch_players import calculate_player_rating, get_fixtures, analyze_squad_optimization

st.set_page_config(page_title="My Account", page_icon="👤", layout="wide")
st.title("👤 My FPL Account")
st.markdown("*Live data from FPL — transfer advice based on your actual squad*")
st.divider()

def get_transfer_history(team_id):
    url = f"https://fantasy.premierleague.com/api/entry/{team_id}/transfers/"
    response = requests.get(url)
    return response.json()

def get_team_info(team_id):
    url = f"https://fantasy.premierleague.com/api/entry/{team_id}/"
    response = requests.get(url)
    return response.json()

def get_squad_picks(team_id, current_gw):
    url = f"https://fantasy.premierleague.com/api/entry/{team_id}/event/{current_gw}/picks/"
    response = requests.get(url)
    return response.json()

def smart_batch_rate_players(data, fixtures_df, squad_ids):
    """
    Rate only squad players + top 50 per position (not all 700 players).
    This is much faster than rating everyone.
    """
    all_players = data["elements"]
    potential_replacements = set()
    
    # Get top 50 players per position by total points
    for position in [1, 2, 3, 4]:
        position_players = [p for p in all_players if p["element_type"] == position]
        position_players_sorted = sorted(position_players, key=lambda x: x.get("total_points", 0), reverse=True)
        for p in position_players_sorted[:50]:
            potential_replacements.add(p["id"])
    
    # Combine squad + top replacements
    players_to_rate = set(squad_ids) | potential_replacements
    
    # Rate only these players
    ratings_cache = {}
    for player in all_players:
        if player["id"] in players_to_rate:
            player_row = pd.Series(player)
            player_row["price"] = player["now_cost"] / 10
            try:
                rating = calculate_player_rating(player_row, fixtures_df)
                if rating:
                    ratings_cache[player["id"]] = rating
            except:
                continue
    
    return ratings_cache

def get_cache_filename(gameweek):
    """Returns the cache filename for a specific gameweek"""
    return f"ratings_cache_gw{gameweek}.pkl"

def load_ratings_from_cache(gameweek):
    """Load ratings cache from file if it exists"""
    filename = get_cache_filename(gameweek)
    if os.path.exists(filename):
        try:
            with open(filename, 'rb') as f:
                return pickle.load(f)
        except:
            return None
    return None

def save_ratings_to_cache(gameweek, ratings_cache):
    """Save ratings cache to file"""
    filename = get_cache_filename(gameweek)
    try:
        with open(filename, 'wb') as f:
            pickle.dump(ratings_cache, f)
    except Exception as e:
        st.warning(f"Could not save cache: {e}")

def clear_old_cache_files(current_gw):
    """Delete cache files from previous gameweeks"""
    for file in os.listdir('.'):
        if file.startswith('ratings_cache_gw') and file.endswith('.pkl'):
            try:
                # Extract gameweek number from filename
                gw_num = int(file.replace('ratings_cache_gw', '').replace('.pkl', ''))
                if gw_num < current_gw:
                    os.remove(file)
            except:
                continue

team_id = st.number_input("Enter your FPL Team ID", min_value=1, step=1)

col_a, col_b = st.columns(2)
free_transfers_input = col_a.number_input(
    "Free Transfers Available (check FPL website)",
    min_value=0, max_value=5, value=1, step=1
)
bank_balance_input = col_b.number_input(
    "Bank Balance in £m (check FPL website e.g. 0.5)",
    min_value=0.0, max_value=20.0, value=0.0, step=0.1
)

# Add clear cache button
# Check if cache file exists for any gameweek
cache_files = [f for f in os.listdir('.') if f.startswith('ratings_cache_gw') and f.endswith('.pkl')]
if cache_files:
    # Extract gameweek numbers from files
    gw_numbers = []
    for f in cache_files:
        try:
            gw_num = int(f.replace('ratings_cache_gw', '').replace('.pkl', ''))
            gw_numbers.append(gw_num)
        except:
            continue
    
    if gw_numbers:
        cached_gw = max(gw_numbers)  # Show the most recent cached gameweek
        if st.button(f"🔄 Clear Cache (GW {cached_gw})"):
            # Delete all cache files
            for f in cache_files:
                try:
                    os.remove(f)
                except:
                    continue
            # Also clear session state
            if "ratings_cache" in st.session_state:
                del st.session_state["ratings_cache"]
            if "cached_gameweek" in st.session_state:
                del st.session_state["cached_gameweek"]
            st.success("Cache cleared! Click Load My Account to regenerate.")
            st.rerun()

if st.button("Load My Account"):
    with st.spinner("Fetching your FPL data..."):
        try:
            team_info = get_team_info(int(team_id))

            if "detail" in team_info:
                st.error("Team ID not found. Please check and try again.")
                st.stop()

            data = get_fpl_data()
            current_gw = next(gw["id"] for gw in data["events"] if gw["is_current"])
            picks = get_squad_picks(int(team_id), current_gw)

            team_stats, _ = get_current_season_stats(data)
            predictions = get_gameweek_predictions(data, team_stats)
            
            # Check if ratings cache exists for current gameweek (file-based cache)
            ratings_cache = load_ratings_from_cache(current_gw)
            
            if ratings_cache is None:
                # No cache file exists - generate ratings
                st.info(f"🔄 Generating player ratings for Gameweek {current_gw}... (this takes ~40 seconds)")
                fixtures_df = get_fixtures()
                squad_ids = [p["element"] for p in picks["picks"]]
                ratings_cache = smart_batch_rate_players(data, fixtures_df, squad_ids)
                
                # Save to file for persistence
                save_ratings_to_cache(current_gw, ratings_cache)
                
                # Clean up old gameweek cache files
                clear_old_cache_files(current_gw)
                
                st.success(f"✅ Ratings cached for Gameweek {current_gw}")
            else:
                # Use existing cache from file
                st.success(f"✅ Using cached ratings from Gameweek {current_gw} (loaded from file)")
            
            # Store in session state for current session
            st.session_state["cached_gameweek"] = current_gw
            st.session_state["ratings_cache"] = ratings_cache

            st.session_state["team_id"] = int(team_id)
            st.session_state["team_info"] = team_info
            st.session_state["transfers"] = get_transfer_history(int(team_id))
            st.session_state["picks"] = picks
            st.session_state["current_gw"] = current_gw
            st.session_state["free_transfers"] = int(free_transfers_input)
            st.session_state["bank_balance"] = float(bank_balance_input)
            st.session_state["predictions"] = predictions
            st.session_state["transfer_decisions"] = {}

        except Exception as e:
            st.error(f"Error loading account: {e}")

if "team_info" not in st.session_state:
    st.info("Enter your FPL Team ID and transfer details above, then click Load My Account.")
    st.stop()

team_info = st.session_state["team_info"]
transfers = st.session_state["transfers"]
picks_data = st.session_state["picks"]
current_gw = st.session_state["current_gw"]
free_transfers = st.session_state["free_transfers"]
bank_balance = st.session_state["bank_balance"]
predictions = st.session_state.get("predictions", [])
ratings_cache = st.session_state.get("ratings_cache", {})

if "transfer_decisions" not in st.session_state:
    st.session_state["transfer_decisions"] = {}

data = get_fpl_data()
fixtures_df = get_fixtures()
elements = {p["id"]: p for p in data["elements"]}
teams_map = {team["id"]: team["name"] for team in data["teams"]}
positions = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
players_map = {p["id"]: p["web_name"] for p in data["elements"]}
name_to_id = {p["web_name"]: p["id"] for p in data["elements"]}

pred_by_team = {}
for pred in predictions:
    pred_by_team[pred["home_team"]] = pred
    pred_by_team[pred["away_team"]] = pred

banker_pred = next((p for p in predictions if p.get("banker")), None)

st.subheader("👤 Team Overview")
col1, col2, col3, col4 = st.columns(4)
col1.metric("Manager", f"{team_info['player_first_name']} {team_info['player_last_name']}")
col2.metric("Team Name", team_info["name"])
col3.metric("Overall Rank", f"{team_info['summary_overall_rank']:,}")
col4.metric("Total Points", team_info["summary_overall_points"])

if banker_pred:
    banker_teams = {banker_pred["home_team"], banker_pred["away_team"]}
    squad_team_names = set()
    if "picks" in st.session_state and "picks" in picks_data:
        for pick in picks_data["picks"]:
            pid = pick["element"]
            if pid in elements:
                squad_team_names.add(teams_map[elements[pid]["team"]])
    overlap = banker_teams & squad_team_names
    if overlap:
        overlapping_team = list(overlap)[0]
        st.success(f"🏦 **Banker Alert:** You own players from **{overlapping_team}** — involved in this week's most confident prediction: **{banker_pred['home_team']} vs {banker_pred['away_team']}** ({banker_pred['confidence']} confidence). Consider captaining your player from this fixture.")

st.divider()

st.subheader("💳 Transfer Bank")
total_transfers = len(transfers)

transfers_by_gw = {}
for t in transfers:
    gw = t["event"]
    transfers_by_gw[gw] = transfers_by_gw.get(gw, 0) + 1

point_hits = 0
free_bank = 1
for gw in range(1, current_gw + 1):
    made = transfers_by_gw.get(gw, 0)
    hits = max(0, made - free_bank)
    point_hits += hits * 4
    free_used = min(made, free_bank)
    free_bank = free_bank - free_used
    if gw < current_gw:
        free_bank = min(free_bank + 1, 2)

col1, col2, col3 = st.columns(3)
col1.metric("Free Transfers Available", free_transfers)
col2.metric("Total Transfers Made", total_transfers)
col3.metric("Points Lost to Hits", point_hits)
st.divider()

if "picks" in st.session_state and "picks" in picks_data:
    pick_list = picks_data["picks"]

    starting_ids = [p["element"] for p in pick_list if p["position"] <= 11]
    bench_ids = [p["element"] for p in sorted(pick_list, key=lambda x: x["position"]) if p["position"] > 11]

    starting_ratings = []
    bench_ratings = []

    # FIX 1 - Use cached ratings instead of recalculating
    with st.spinner("Rating your squad..."):
        for pid in starting_ids:
            if pid in ratings_cache:
                starting_ratings.append(ratings_cache[pid])

        for pid in bench_ids:
            if pid in ratings_cache:
                bench_ratings.append(ratings_cache[pid])

    # Calculate last 5 gameweeks average for captain selection
    def get_last_5_gw_average(player_name):
        """Get average points from last 5 gameweeks for captain selection"""
        player_id = next((pid for pid in starting_ids if elements.get(pid, {}).get("web_name") == player_name), None)
        if not player_id:
            return 0
        
        try:
            from fetch_players import get_player_history
            history = get_player_history(player_id)
            
            # Get last 5 games where player actually played (minutes > 0)
            last_5_played = history[history["minutes"] > 0].tail(5)
            
            if len(last_5_played) == 0:
                return 0
            
            avg_points = last_5_played["total_points"].sum() / len(last_5_played)
            return avg_points
        except:
            return 0
    
    def get_fixture_boost(player_name):
        """Get fixture quality boost for captain selection (0 to 1 multiplier)"""
        player_id = next((pid for pid in starting_ids if elements.get(pid, {}).get("web_name") == player_name), None)
        if not player_id:
            return 1.0
        
        team_name = teams_map.get(elements[player_id]["team"], "")
        pred = pred_by_team.get(team_name)
        if not pred:
            return 1.0  # No prediction, neutral
        
        # Determine team's win probability
        if pred["home_team"] == team_name:
            their_prob = pred["home_win_prob"]
        else:
            their_prob = pred["away_win_prob"]
        
        confidence = pred["confidence"]
        
        # Calculate boost based on win probability and confidence
        if their_prob >= 60 and confidence == "HIGH":
            return 1.25  # 25% boost for great fixture
        elif their_prob >= 55 and confidence == "HIGH":
            return 1.15  # 15% boost for good HIGH confidence
        elif their_prob >= 50 and confidence in ["HIGH", "MEDIUM"]:
            return 1.10  # 10% boost for decent fixture
        elif their_prob >= 45:
            return 1.0   # Neutral
        elif their_prob < 35:
            return 0.85  # 15% penalty for tough fixture
        else:
            return 0.95  # Small penalty for unfavourable
    
    # Add last 5 GW average and fixture-adjusted score to each rating
    for rating in starting_ratings:
        rating["last_5_avg"] = get_last_5_gw_average(rating["name"])
        rating["fixture_boost"] = get_fixture_boost(rating["name"])
        # Captain score = form + fixture quality
        rating["captain_score"] = rating["last_5_avg"] * rating["fixture_boost"]
    
    # Sort by captain score (form x fixture quality)
    starting_ratings_sorted = sorted(starting_ratings, key=lambda x: x["captain_score"], reverse=True)

    st.subheader("🌟 Captain & Vice Captain Picks")
    st.markdown("*Based on last 5 gameweeks form + next fixture quality — best players who will deliver when doubled*")

    def get_fixture_label(player_name):
        player_id = next((pid for pid in starting_ids if elements.get(pid, {}).get("web_name") == player_name), None)
        if player_id is None:
            return ""
        team_name = teams_map.get(elements[player_id]["team"], "")
        pred = pred_by_team.get(team_name)
        if not pred:
            return ""
        if pred["home_team"] == team_name:
            their_prob = pred["home_win_prob"]
            draw_prob = pred["draw_prob"]
        else:
            their_prob = pred["away_win_prob"]
            draw_prob = pred["draw_prob"]
        
        # Prioritize high win probability
        if their_prob >= 55 and pred["confidence"] == "HIGH":
            return " 🔥 Great fixture"
        elif their_prob >= 50 and pred["confidence"] == "MEDIUM":
            return " 🟢 Good fixture"
        # Show draws as stable
        elif draw_prob >= 35:
            return " 🔵 Likely draw (stable)"
        elif their_prob < 35:
            return " ⚠️ Tough fixture"
        elif their_prob >= 40:
            return " 🟡 Neutral fixture"
        return ""

    if len(starting_ratings_sorted) >= 2:
        captain = starting_ratings_sorted[0]
        vice = starting_ratings_sorted[1]
        cap_fix = get_fixture_label(captain["name"])
        vice_fix = get_fixture_label(vice["name"])
        
        # Explain the captain choice
        cap_boost_pct = int((captain["fixture_boost"] - 1) * 100)
        vice_boost_pct = int((vice["fixture_boost"] - 1) * 100)
        
        cap_reason = f"Form: {round(captain['last_5_avg'], 1)} pts/game"
        if cap_boost_pct > 0:
            cap_reason += f" + {cap_boost_pct}% fixture boost = {round(captain['captain_score'], 1)} captain score"
        elif cap_boost_pct < 0:
            cap_reason += f" {cap_boost_pct}% fixture penalty = {round(captain['captain_score'], 1)} captain score"
        else:
            cap_reason += f" = {round(captain['captain_score'], 1)} captain score"
        
        vice_reason = f"Form: {round(vice['last_5_avg'], 1)} pts/game"
        if vice_boost_pct > 0:
            vice_reason += f" + {vice_boost_pct}% fixture boost = {round(vice['captain_score'], 1)} captain score"
        elif vice_boost_pct < 0:
            vice_reason += f" {vice_boost_pct}% fixture penalty = {round(vice['captain_score'], 1)} captain score"
        else:
            vice_reason += f" = {round(vice['captain_score'], 1)} captain score"
        
        col1, col2 = st.columns(2)
        col1.success(f"⭐ **Captain: {captain['name']}**{cap_fix}\n\n{cap_reason}")
        col2.info(f"🔵 **Vice Captain: {vice['name']}**{vice_fix}\n\n{vice_reason}")

    st.divider()

    # INTEGRATED: Smart Transfer Recommendations + Squad Optimization
    st.subheader("🔄 Smart Transfer Recommendations")
    st.markdown("*Priority-based transfer advice: SELL recommendations first, then value upgrade opportunities*")
    
    all_squad_ids = starting_ids + bench_ids
    all_ratings = starting_ratings + bench_ratings
    
    # Get optimization insights
    optimization = analyze_squad_optimization(all_ratings, data, ratings_cache)
    
    # Separate SELL/CONSIDER SELLING from optimization opportunities
    sell_candidates = [r for r in all_ratings if r["recommendation"] in ["SELL", "CONSIDER SELLING"]]
    sell_candidates = sorted(sell_candidates, key=lambda x: x["total_rating"])  # Worst rated first
    
    # Get optimization opportunities that aren't already flagged for selling
    sell_names = {r["name"] for r in sell_candidates}
    optimization_opportunities = [op for op in optimization["overpriced_with_swaps"] if op["player"] not in sell_names]
    
    transfers_to_use = min(len(sell_candidates), free_transfers)
    priority_sells = sell_candidates[:transfers_to_use]
    
    total_transfer_needs = len(sell_candidates) + len(optimization_opportunities)
    
    if total_transfer_needs == 0:
        st.success("✅ Your squad looks excellent — no urgent transfers or obvious upgrades needed!")
    else:
        # Summary message
        extra_hits = max(0, len(sell_candidates) - free_transfers)
        hit_cost = extra_hits * 4
        
        if len(sell_candidates) > 0:
            if extra_hits > 0:
                st.warning(f"⚠️ **{len(sell_candidates)} URGENT** transfers needed ({free_transfers} free, {extra_hits} = {hit_cost} pts hit). Showing {transfers_to_use} highest priority below.")
            else:
                st.success(f"✅ **{len(sell_candidates)} recommended transfer(s)** fit within your {free_transfers} free transfer(s) — no points hit needed!")
        
        if len(optimization_opportunities) > 0:
            st.info(f"💡 **{len(optimization_opportunities)} value upgrade(s)** available — consider when you have spare transfers.")

    st.divider()
    
    # SECTION 1: SELL RECOMMENDATIONS (highest priority)
    if len(sell_candidates) > 0:
        st.markdown("### 🚨 Priority Transfers (SELL Recommendations)")
        st.markdown("*These players are underperforming and should be transferred out*")
        st.divider()
        
        total_sell_value = 0
        for r in priority_sells:
            pid = next((p for p in all_squad_ids if elements.get(p, {}).get("web_name") == r["name"]), None)
            if pid:
                total_sell_value += elements[pid]["now_cost"] / 10
        total_sell_value = round(total_sell_value, 1)
        combined_budget = round(total_sell_value + bank_balance, 1)
        bank_share = round(bank_balance / transfers_to_use, 1) if transfers_to_use > 0 else 0.0

        st.info(f"💰 Selling these {transfers_to_use} player(s) raises **£{total_sell_value}m** + your bank **£{bank_balance}m** = **£{combined_budget}m total**. Bank split equally as **£{bank_share}m per slot**.")

        all_fpl_players = data["elements"]
        already_recommended = set()

        for r in priority_sells:
            player_id = next((pid for pid in all_squad_ids if elements.get(pid, {}).get("web_name") == r["name"]), None)
            if player_id is None:
                continue

            player = elements[player_id]
            position = player["element_type"]
            position_name = positions[position]
            selling_price = player["now_cost"] / 10
            budget_per_slot = round(selling_price + bank_share, 1)

            min_rating_required = {"SELL": 5.0, "CONSIDER SELLING": 6.0}.get(r["recommendation"], 5.0)

            # Clear explanation of WHY to sell
            why_sell = f"**Why sell:** {r['recommendation']} - Rating {r['total_rating']:.1f}/10"
            if r['recommendation'] == "SELL":
                why_sell += " (significant underperformance, urgent transfer)"
            else:
                why_sell += " (underperforming, consider upgrading)"
            
            st.markdown(f"### ❌ {r['name']} ({position_name}) — £{selling_price}m")
            st.markdown(why_sell)
            st.markdown(f"**Your budget for replacement:** £{selling_price}m (selling price) + £{bank_share}m (bank share) = **£{budget_per_slot}m**")

            candidates = [
                p for p in all_fpl_players
                if p["element_type"] == position
                and p["now_cost"] / 10 <= budget_per_slot
                and p["id"] != player_id
                and p["id"] not in all_squad_ids
                and p["web_name"] not in already_recommended
            ]

            # Use cached ratings
            candidate_ratings = []
            for c in candidates[:50]:
                if c["id"] in ratings_cache:
                    candidate_ratings.append(ratings_cache[c["id"]])

            candidate_ratings = sorted(candidate_ratings, key=lambda x: x["value_score"], reverse=True)  # Best value first
            candidate_ratings = [c for c in candidate_ratings if c["total_rating"] >= min_rating_required][:2]

            if candidate_ratings:
                already_recommended.update([r2["name"] for r2 in candidate_ratings])
                rec_rows = []
                for r2 in candidate_ratings:
                    cand_id = name_to_id.get(r2["name"])
                    fixture_str = "No fixture"
                    fixture_outlook = "—"
                    if cand_id and cand_id in elements:
                        cand_team_name = teams_map.get(elements[cand_id]["team"], "")
                        cand_pred = pred_by_team.get(cand_team_name)
                        if cand_pred:
                            fixture_str = f"{cand_pred['home_team']} vs {cand_pred['away_team']}"
                            if cand_pred["home_team"] == cand_team_name:
                                their_prob = cand_pred["home_win_prob"]
                            else:
                                their_prob = cand_pred["away_win_prob"]
                            if their_prob >= 55:
                                fixture_outlook = f"🟢 Favoured ({their_prob}%)"
                            elif their_prob >= 40:
                                fixture_outlook = f"🟡 Neutral ({their_prob}%)"
                            else:
                                fixture_outlook = f"🔴 Unfavoured ({their_prob}%)"
                    
                    rating_gain = round(r2["total_rating"] - r["total_rating"], 1)
                    gain_str = f"+{rating_gain}" if rating_gain > 0 else f"{rating_gain}"
                    
                    rec_rows.append({
                        "Name": r2["name"],
                        "Price": f"£{r2['price']}m",
                        "Rating": f"{r2['total_rating']:.1f}",
                        "Value": f"{r2['value_score']:.2f}",
                        "Rating Gain": gain_str,
                        "Recommendation": r2["recommendation"],
                        "Next Fixture": fixture_str,
                        "Fixture": fixture_outlook
                    })

                st.markdown("**📊 Top 2 Replacements (sorted by value):**")
                st.dataframe(pd.DataFrame(rec_rows), use_container_width=True, hide_index=True)

                st.markdown("**Your decision:**")
                decision_cols = st.columns(len(candidate_ratings) + 1)

                for idx, r2 in enumerate(candidate_ratings):
                    btn_label = f"✅ Choose {r2['name']}"
                    if decision_cols[idx].button(btn_label, key=f"choose_{r['name']}_{r2['name']}"):
                        st.session_state["transfer_decisions"][r["name"]] = {
                            "action": "transfer",
                            "bring_in": r2["name"],
                            "bring_in_price": r2["price"],
                            "position": position_name
                        }
                        st.rerun()

                if decision_cols[-1].button("🔒 No Change", key=f"nochange_{r['name']}"):
                    st.session_state["transfer_decisions"][r["name"]] = {
                        "action": "keep",
                        "bring_in": None,
                        "position": position_name
                    }
                    st.rerun()

                decision = st.session_state["transfer_decisions"].get(r["name"])
                if decision:
                    if decision["action"] == "transfer":
                        st.success(f"✔️ Decision saved: Sell **{r['name']}**, bring in **{decision['bring_in']}**")
                    else:
                        st.info(f"🔒 Decision saved: Keep **{r['name']}** for now")

            else:
                st.info("No suitable replacements found within your budget and rating threshold for this position.")
                if st.button("🔒 No Change", key=f"nochange_only_{r['name']}"):
                    st.session_state["transfer_decisions"][r["name"]] = {
                        "action": "keep",
                        "bring_in": None,
                        "position": position_name
                    }
                    st.rerun()

            st.divider()
    
    # SECTION 2: VALUE UPGRADE OPPORTUNITIES (lower priority)
    if len(optimization_opportunities) > 0:
        st.markdown("### 💡 Value Upgrade Opportunities")
        st.markdown("*Players below position average value with better alternatives available — consider when you have spare transfers*")
        st.divider()
        
        pos_names = {1: "GK", 2: "DEF", 3: "MID", 4: "FWD"}
        
        for op in optimization_opportunities:
            value_gap_pct = int(((op['position_avg'] - op['value_score']) / op['position_avg']) * 100)
            
            st.markdown(f"### 🔄 {op['player']} ({pos_names[op['position']]}) — £{op['price']}m")
            st.markdown(f"**Rating:** {op['rating']:.1f}/10 | **Value Score:** {op['value_score']:.2f}")
            st.markdown(f"**Why consider upgrading:** Value score is **{value_gap_pct}% below** position average ({op['value_score']:.2f} vs {op['position_avg']}). **Costing £{op['price']}m** — you can get better value.")
            
            # Show if player is expensive
            if op['price'] >= 10:
                st.markdown(f"💰 **Premium price (£{op['price']}m)** — consider downgrading to free up funds.")
            
            st.markdown("**💡 Better Alternatives:**")
            swap_rows = []
            for alt in op['alternatives']:
                rating_gain = round(alt['rating'] - op['rating'], 1)
                value_gain_pct = int(((alt['value_score'] - op['value_score']) / op['value_score']) * 100)
                
                gain_str = f"+{rating_gain} rating" if rating_gain > 0 else "Similar rating"
                if alt['savings'] > 0:
                    gain_str += f", save £{alt['savings']}m"
                
                swap_rows.append({
                    "Replacement": alt["name"],
                    "Price": f"£{alt['price']}m",
                    "Rating": f"{alt['rating']:.1f}",
                    "Value Score": f"{alt['value_score']:.2f}",
                    "Value Better By": f"+{value_gain_pct}%",
                    "Upgrade": gain_str
                })
            st.dataframe(pd.DataFrame(swap_rows), use_container_width=True, hide_index=True)
            st.divider()
    
    # Position allocation suggestions
    if optimization["position_suggestions"]:
        st.markdown("### 📊 Budget Allocation Suggestion")
        for ps in optimization["position_suggestions"]:
            st.markdown(f"**{ps['from_position']}** are scoring **{ps['ppg_difference']} fewer points per game** than **{ps['to_position']}** on average this season.")
            st.markdown(f"Current squad: {ps['current_allocation']}")
            st.markdown(f"💡 **Suggested:** {ps['suggested_allocation']}")
            st.markdown("*This respects FPL squad rules (2 GK, 5 DEF, 5 MID, 3 FWD max)*")
        st.divider()

    # Show Proposed Squad
    st.divider()
    if len(sell_candidates) > 0:
        st.subheader("📋 Your Proposed Squad After Transfers")
        st.markdown("*Reflecting your transfer decisions above*")

        decisions = st.session_state["transfer_decisions"]
        final_starting = []
        final_bench = []

        for r in starting_ratings:
            decision = decisions.get(r["name"])
            if decision and decision["action"] == "transfer":
                final_starting.append({
                    "Name": decision["bring_in"],
                    "Position": positions[elements[next((pid for pid in all_squad_ids if elements.get(pid, {}).get("web_name") == r["name"]), 0)]["element_type"]],
                    "Status": "🔄 Transfer In"
                })
            else:
                final_starting.append({
                    "Name": r["name"],
                    "Position": positions[elements[next((pid for pid in all_squad_ids if elements.get(pid, {}).get("web_name") == r["name"]), 0)]["element_type"]],
                    "Status": "✅ Kept" if r["name"] in decisions else "—"
                })

        for b in bench_ratings:
            final_bench.append({
                "Name": b["name"],
                "Position": positions[elements[next((pid for pid in all_squad_ids if elements.get(pid, {}).get("web_name") == b["name"]), 0)]["element_type"]],
                "Status": "🪑 Sub"
            })

        if final_starting:
            st.markdown("**Starting XI:**")
            st.dataframe(pd.DataFrame(final_starting), use_container_width=True, hide_index=True)

        if final_bench:
            st.markdown("**Bench (in sub order):**")
            st.dataframe(pd.DataFrame(final_bench), use_container_width=True, hide_index=True)

else:
    st.info("Load your account above to see captain picks, bench order, and transfer advice.")

st.divider()
st.subheader("📋 Full Transfer History")

if transfers:
    rows = []
    for t in transfers:
        rows.append({
            "GW": t["event"],
            "Player In": players_map.get(t["element_in"], f"ID {t['element_in']}"),
            "Player Out": players_map.get(t["element_out"], f"ID {t['element_out']}"),
            "Bought At": f"£{t['element_in_cost'] / 10}m",
            "Sold At": f"£{t['element_out_cost'] / 10}m",
        })
    df = pd.DataFrame(rows).sort_values("GW", ascending=False)
    st.dataframe(df, use_container_width=True, hide_index=True)
else:
    st.info("No transfers made yet this season.")