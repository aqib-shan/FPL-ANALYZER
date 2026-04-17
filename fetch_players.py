import requests
import pandas as pd

#URL 
url = "https://fantasy.premierleague.com/api/bootstrap-static/"

#Sends request to URL
response = requests.get(url)

#convert to python dictionary
data = response.json()

#pull out the players list
players_raw = data["elements"]

#convert list to table
players_df = pd.DataFrame(players_raw)

#print how many player and columns exist
print("Total players:",len(players_df))
print("Columns:", players_df.columns.tolist())

#keep the columns we need
columns_we_need = [
    "id",
    "first_name",
    "second_name",
    "web_name",
    "team",
    "element_type",
    "total_points",
    "points_per_game",
    "minutes",
    "goals_scored",
    "assists",
    "clean_sheets",
    "now_cost",
    "form",
    "selected_by_percent",
    "news",
    "chance_of_playing_next_round",
    "chance_of_playing_this_round",
    "bonus"
]

players_df = players_df[columns_we_need]

#fix the price by dividing by 10
players_df = players_df.copy()
players_df["price"] = players_df["now_cost"] / 10

print(players_df.head())


#find player by name
def find_player(name):
    result = players_df[
        players_df["web_name"].str.contains(name, case=False)
    ]
    return result

#example Salah
salah = find_player("Salah")
print(salah)


#get last 10 gameweeks
def get_player_history(player_id):

    #we fetch player id so f
    url = f"https://fantasy.premierleague.com/api/element-summary/{player_id}/"

    #fetch the data
    response= requests.get(url)
    data = response.json()

    #pull out the history
    history = data["history"]

    #convert to table
    history_df = pd.DataFrame(history)

    #keep only columns we care about
    cols = [
        "round",
        "opponent_team",
        "total_points",
        "minutes",
        "goals_scored",
        "assists",
        "bonus",
        "was_home"
    ]

    history_df = history_df[cols]

    #return only last 10
    return history_df.tail(10)

#get salah id from his row
salah_id = salah["id"].values[0]
print("Salahs ID:", salah_id)

#get his last 10
salah_history = get_player_history(salah_id)
print(salah_history)

#calculating first 40% of the score

def calculate_form_score(history_df,element_type,news=""):

    position_averages = {1: 4.5, 2: 4.8, 3: 5.2, 4: 4.5}

    played = []
    partial = []
    absent_warnings = []

    for _,row in history_df.iterrows(): #_ cause it skips the index while for looping as not required
        minutes = row["minutes"]
        points = row["total_points"]
        gameweek = row["round"]

        if minutes == 0:
            reason = news if news else "Did not play - reason unknown"
            absent_warnings.append(f"GW{gameweek}: {reason}")
        
        elif minutes <= 45:
            partial.append(points * 0.5)
        
        else:
            played.append(points)
        
    all_weighted = played + partial

    if len(all_weighted) == 0:
        return 0.0, absent_warnings
        
    weighted_average = sum(all_weighted)/len(all_weighted)

    position_avg = position_averages[element_type]
    ratio = weighted_average / position_avg   #to get how good the player is doing according to the position

    form_score = min((ratio ** 1.5) * 5,10) #to scale it to 10 and cap at 10 at average gives 5 double gives 10 and so on
    form_score = round(form_score,2)

    return form_score, absent_warnings
    
salah_info = salah.iloc[0]
element_type = salah_info["element_type"]
news = salah_info["news"]

form_score, warnings = calculate_form_score(salah_history, element_type, news)

print(f"Salah form score: {form_score}")
print(f"Warnings: {warnings}")

#consistency score
def calculate_consistency_score(history_df):
    played = history_df[history_df['minutes'] > 45]['total_points'].tolist()
    
    if len(played) < 2:
        return 5.0
    
    # Calculate mean manually
    mean = sum(played) / len(played)
    
    # Calculate standard deviation manually
    variance = sum((x - mean) ** 2 for x in played) / len(played)
    std_dev = variance ** 0.5
    
    # Scale std dev against max of 6.0
    max_std_dev = 6.0
    std_dev_scaled = min(std_dev / max_std_dev, 1.0)
    
    # Base consistency from low deviation
    base_consistency = (1 - std_dev_scaled) * 7
    
    # Reward for high average score
    mean_bonus = min((mean / 8.0) * 3, 3)
    
    consistency_score = round(min(base_consistency + mean_bonus, 10), 2)
    return consistency_score

consistency_score = calculate_consistency_score(salah_history)
print(f"Salah consistency score: {consistency_score}")

#get the fixtures
def get_fixtures():
    url = "https://fantasy.premierleague.com/api/fixtures/"
    response = requests.get(url)
    data = response.json()
    fixtures_df = pd.DataFrame(data)
    return fixtures_df

#calculate FDR for next 5 gameweeks
def calculate_fixture_score(team_id, fixtures_df):

    team_fixtures = fixtures_df[
        ((fixtures_df["team_h"] == team_id) | 
         (fixtures_df["team_a"] == team_id)) &
        (fixtures_df["finished"] == False)
    ].head(5)

    if len(team_fixtures) == 0:
        return 5.0, []

    fixture_details = []
    official_fdrs = []   #fdr from fpl
    custom_fdrs = []     #fdr calculated by us based on recent form of opponents

    for _, fixture in team_fixtures.iterrows():
        is_home = fixture["team_h"] == team_id

        if is_home:
            official_fdr = fixture["team_h_difficulty"]
            opponent_id = fixture["team_a"]
        else:
            official_fdr = fixture["team_a_difficulty"]
            opponent_id = fixture["team_h"]

        official_fdrs.append(official_fdr)

        opponent_finished = fixtures_df[
            ((fixtures_df["team_h"] == opponent_id) |
             (fixtures_df["team_a"] == opponent_id)) &
            (fixtures_df["finished"] == True)
        ].tail(5)

        if len(opponent_finished) == 0:   #if no matches taken place both FDR equal
            custom_fdr = official_fdr
        else:
            goals_scored = []
            goals_conceded = []
            wins = []

            for _, past in opponent_finished.iterrows():
                if past["team_h"] == opponent_id:
                    goals_scored.append(past["team_h_score"])
                    goals_conceded.append(past["team_a_score"])
                    wins.append(1 if past["team_h_score"] > past["team_a_score"] else 0)
                else:
                    goals_scored.append(past["team_a_score"])
                    goals_conceded.append(past["team_h_score"])
                    wins.append(1 if past["team_a_score"] > past["team_h_score"] else 0)

            avg_scored = sum(goals_scored) / len(goals_scored)
            avg_conceded = sum(goals_conceded) / len(goals_conceded)
            win_rate = sum(wins) / len(wins)

            attack_strength = min(avg_scored / 1.5, 1.0)   #1.5 goals is kept as a benchmark
            defensive_weakness = min(avg_conceded / 1.5, 1.0)
            form_factor = win_rate

            raw_difficulty = (attack_strength + defensive_weakness + form_factor) / 3   #averages to number between 0 and 1
            custom_fdr = round(1 + (raw_difficulty * 4), 2) #scales to 1 to 5 to match official FDR

        custom_fdrs.append(custom_fdr)

        fixture_details.append({
            "opponent_id": opponent_id,
            "is_home": is_home,
            "official_fdr": official_fdr,
            "custom_fdr": custom_fdr
        })

    # Cap custom FDR to within 1.0 of official so it cannot wildly override it
    capped_custom = []
    for off, cust in zip(official_fdrs, custom_fdrs):
        capped = max(off - 0.75, min(off + 0.75, cust))
        capped_custom.append(capped)

    avg_official = sum(official_fdrs) / len(official_fdrs)
    avg_custom = sum(capped_custom) / len(capped_custom)

    # Trust official FDR heavily, use custom only as a small adjustment
    avg_fdr = (avg_official * 0.75) + (avg_custom * 0.25)

    fixture_score = round(10 - ((avg_fdr - 1) / 4 * 10), 2) #inverts FDR so easy fixtures scores higher
    fixture_score = max(0, min(fixture_score, 10))

    return fixture_score, fixture_details

fixtures_df = get_fixtures()
salah_team_id = salah_info["team"]

fixture_score, fixture_details = calculate_fixture_score(
    salah_team_id, fixtures_df
)

print(f"Salah fixture score: {fixture_score}")
print(f"Fixture details: {fixture_details}")

#availability score and risk flag
def calculate_availability_score(history_df, news, chance_of_playing_next_round):

    played_count = 0

    for _, row in history_df.iterrows():
        if row["minutes"] > 45:
            played_count += 1

    base_score = (played_count / 10) * 10

    modifier = 0.0

    if chance_of_playing_next_round is not None:
        if chance_of_playing_next_round == 100:
            modifier += 0.5
        elif chance_of_playing_next_round < 75:
            modifier -= 2.0

    news_lower = news.lower() if news else ""

    if "injury" in news_lower or "injured" in news_lower:
        modifier -= 1.5
    elif "doubt" in news_lower:
        modifier -= 1.0

    availability_score = base_score + modifier
    availability_score = max(0, min(availability_score, 10))
    availability_score = round(availability_score, 2)

    risk_flag = ""

    if played_count >= 8 and ("injury" not in news_lower and "doubt" not in news_lower):
        risk_flag = "LOW RISK"
    elif played_count >= 6 or "doubt" in news_lower:
        risk_flag = "MEDIUM RISK"
    else:
        risk_flag = "HIGH RISK"

    return availability_score, risk_flag

chance = salah_info["chance_of_playing_next_round"]
news = salah_info["news"]

availability_score, risk_flag = calculate_availability_score(
    salah_history, news, chance
)

print(f"Salah availability score: {availability_score}")
print(f"Salah risk flag: {risk_flag}")


#calculate the final rating and recommendation
def calculate_player_rating(player_row, fixtures_df):

    player_id = player_row["id"]
    element_type = player_row["element_type"]
    news = player_row["news"] if player_row["news"] else ""
    chance = player_row["chance_of_playing_next_round"]
    price = player_row["price"]
    team_id = player_row["team"]

    history_df = get_player_history(player_id)

    if len(history_df) == 0:
        return None

    form_score, warnings = calculate_form_score(
        history_df, element_type, news
    )

    consistency_score = calculate_consistency_score(history_df)

    fixture_score, fixture_details = calculate_fixture_score(
        team_id, fixtures_df
    )

    availability_score, risk_flag = calculate_availability_score(
        history_df, news, chance
    )

    total_rating = round(
        (form_score * 0.45) +
        (consistency_score * 0.25) +
        (fixture_score * 0.15) +
        (availability_score * 0.15),
        2
    )

    thresholds = {
        1: {'essential': 5.66, 'strong_buy': 5.21, 'hold': 4.05, 'consider_selling': 3.20},
        2: {'essential': 5.51, 'strong_buy': 4.71, 'hold': 3.34, 'consider_selling': 2.80},
        3: {'essential': 5.57, 'strong_buy': 4.63, 'hold': 3.20, 'consider_selling': 2.60},
        4: {'essential': 5.85, 'strong_buy': 4.81, 'hold': 2.90, 'consider_selling': 2.40}
    }

    pos = player_row['element_type']
    t = thresholds[pos]

    zero_minute_gameweeks = (history_df["minutes"].tail(5) == 0).sum()

    if zero_minute_gameweeks >= 2 or availability_score <= 1.0:
        recommendation = "SELL"
    elif total_rating >= t['essential']:
        recommendation = "ESSENTIAL"
    elif total_rating >= t['strong_buy']:
        recommendation = "STRONG BUY"
    elif total_rating >= t['hold']:
        recommendation = "HOLD"
    elif total_rating >= t['consider_selling']:
        recommendation = "CONSIDER SELLING"
    else:
        recommendation = "SELL"

    value_score = round(total_rating / price, 2) if price > 0 else 0.0

    return {
        "name": player_row["web_name"],
        "total_rating": total_rating,
        "recommendation": recommendation,
        "risk_flag": risk_flag,
        "value_score": value_score,
        "price": price,
        "form_score": form_score,
        "consistency_score": consistency_score,
        "fixture_score": fixture_score,
        "availability_score": availability_score,
        "warnings": warnings,
        "fixture_details": fixture_details
    }

salah_row = find_player("Salah").iloc[0]
rating_result = calculate_player_rating(salah_row, fixtures_df)

print(f"Player: {rating_result['name']}")
print(f"Total Rating: {rating_result['total_rating']}")
print(f"Recommendation: {rating_result['recommendation']}")
print(f"Risk Flag: {rating_result['risk_flag']}")
print(f"Value Score: {rating_result['value_score']}")
print(f"Price: £{rating_result['price']}m")
print(f"Form Score: {rating_result['form_score']}")
print(f"Consistency Score: {rating_result['consistency_score']}")
print(f"Fixture Score: {rating_result['fixture_score']}")
print(f"Availability Score: {rating_result['availability_score']}")
print(f"Warnings: {rating_result['warnings']}")
    
def batch_rate_all_players(data, fixtures_df):
    """
    Rate all players at once and return a dictionary keyed by player ID.
    This prevents recalculating ratings multiple times.
    
    Args:
        data: FPL bootstrap-static data dictionary
        fixtures_df: DataFrame of fixtures
    
    Returns:
        Dictionary with player_id as key and rating dict as value
    """
    all_players = data["elements"]
    ratings_cache = {}
    
    for player in all_players:
        player_row = pd.Series(player)
        player_row["price"] = player["now_cost"] / 10
        
        try:
            rating = calculate_player_rating(player_row, fixtures_df)
            if rating:
                ratings_cache[player["id"]] = rating
        except Exception as e:
            # Skip players that fail to rate (no history, API error, etc)
            continue
    
    return ratings_cache


def analyze_squad_optimization(squad_ratings, data, ratings_cache):
    """
    Analyzes squad for value and budget allocation inefficiencies.
    Provides actionable swap suggestions that respect FPL rules.
    
    Args:
        squad_ratings: List of rating dictionaries for current squad
        data: FPL bootstrap-static data dictionary
        ratings_cache: Dictionary of all rated players by ID
    
    Returns:
        Dictionary with optimization suggestions
    """
    all_players = data["elements"]
    
    # Calculate position average value scores from RATED players using ratings_cache
    # This ensures we compare value_score (rating/price) to value_score, not total_points/price
    position_value_scores = {1: [], 2: [], 3: [], 4: []}
    
    for player_id, rating_data in ratings_cache.items():
        player = next((p for p in all_players if p["id"] == player_id), None)
        if not player:
            continue
        
        pos = player["element_type"]
        value_score = rating_data.get("value_score", 0)
        
        if value_score > 0:
            position_value_scores[pos].append(value_score)
    
    # Get average value score per position
    avg_value_by_position = {}
    for pos, values in position_value_scores.items():
        if values:
            avg_value_by_position[pos] = sum(values) / len(values)
        else:
            avg_value_by_position[pos] = 0
    
    # Find overpriced players with better alternatives
    overpriced_with_swaps = []
    
    for player_rating in squad_ratings:
        price = player_rating["price"]
        value_score = player_rating["value_score"]
        rating = player_rating["total_rating"]
        
        # Get player data
        player_data = next((p for p in all_players if p["web_name"] == player_rating["name"]), None)
        if not player_data:
            continue
            
        pos = player_data["element_type"]
        pos_avg_value = avg_value_by_position.get(pos, 0)
        player_id = player_data["id"]
        
        # Flag if below average value (any price) - prioritize expensive underperformers
        if value_score < pos_avg_value:
            # Find better alternatives that are cheaper or same price
            alternatives = []
            
            for alt_player in all_players:
                if alt_player["element_type"] != pos:
                    continue
                if alt_player["id"] == player_id:
                    continue
                if alt_player["id"] not in ratings_cache:
                    continue
                
                alt_price = alt_player["now_cost"] / 10
                alt_rating = ratings_cache[alt_player["id"]]
                
                # Better alternative = cheaper OR same price with better value
                is_cheaper_better = (alt_price < price and alt_rating["value_score"] > value_score)
                is_same_price_better = (abs(alt_price - price) < 0.5 and alt_rating["value_score"] > value_score * 1.2)
                
                if is_cheaper_better or is_same_price_better:
                    alternatives.append({
                        "name": alt_rating["name"],
                        "price": alt_price,
                        "value_score": alt_rating["value_score"],
                        "rating": alt_rating["total_rating"],
                        "savings": round(price - alt_price, 1)
                    })
            
            # Sort by value score and get top 2
            alternatives = sorted(alternatives, key=lambda x: x["value_score"], reverse=True)[:2]
            
            if alternatives:
                # Priority score: higher price + lower value = higher priority to replace
                # Also factor in how much better the best alternative is
                value_gap = pos_avg_value - value_score  # How far below average
                best_alt_value = alternatives[0]["value_score"]
                improvement_potential = best_alt_value - value_score
                priority_score = (price * value_gap) + improvement_potential
                
                overpriced_with_swaps.append({
                    "player": player_rating["name"],
                    "price": price,
                    "rating": player_rating["total_rating"],
                    "value_score": value_score,
                    "position_avg": round(pos_avg_value, 2),
                    "position": pos,
                    "alternatives": alternatives,
                    "priority_score": priority_score,
                    "value_gap": round(value_gap, 2)
                })
    
    # Calculate average points per position this season
    position_avg_points = {1: [], 2: [], 3: [], 4: []}
    
    for player in all_players:
        pos = player["element_type"]
        ppg = player.get("points_per_game", 0)
        
        try:
            ppg = float(ppg) if ppg else 0
        except:
            continue
            
        if ppg > 0:
            position_avg_points[pos].append(ppg)
    
    avg_ppg_by_position = {}
    for pos, ppg_list in position_avg_points.items():
        if ppg_list:
            avg_ppg_by_position[pos] = sum(ppg_list) / len(ppg_list)
        else:
            avg_ppg_by_position[pos] = 0
    
    # Count current squad allocation
    position_counts = {1: 0, 2: 0, 3: 0, 4: 0}
    for player_rating in squad_ratings:
        player_data = next((p for p in all_players if p["web_name"] == player_rating["name"]), None)
        if player_data:
            position_counts[player_data["element_type"]] += 1
    
    # Suggest position reallocation if difference > 0.5 PPG
    # BUT respect FPL rules: 2 GK, 5 DEF, 5 MID, 3 FWD
    position_suggestions = []
    positions_sorted = sorted(avg_ppg_by_position.items(), key=lambda x: x[1], reverse=True)
    
    pos_names = {1: "Goalkeepers", 2: "Defenders", 3: "Midfielders", 4: "Forwards"}
    pos_limits = {1: 2, 2: 5, 3: 5, 4: 3}  # FPL squad limits
    
    # Only suggest if within FPL rules
    for i in range(len(positions_sorted)):
        for j in range(i + 1, len(positions_sorted)):
            high_pos = positions_sorted[i][0]
            high_ppg = positions_sorted[i][1]
            low_pos = positions_sorted[j][0]
            low_ppg = positions_sorted[j][1]
            
            ppg_diff = high_ppg - low_ppg
            
            # Check if significant difference AND within rules
            if ppg_diff > 0.5:
                current_high = position_counts[high_pos]
                current_low = position_counts[low_pos]
                
                # Can only swap if we can reduce low position and increase high position
                can_reduce_low = current_low > 1 if low_pos == 1 else current_low > 3
                can_increase_high = current_high < pos_limits[high_pos]
                
                if can_reduce_low and can_increase_high:
                    position_suggestions.append({
                        "from_position": pos_names[low_pos],
                        "to_position": pos_names[high_pos],
                        "ppg_difference": round(ppg_diff, 2),
                        "current_allocation": f"{current_low} {pos_names[low_pos]} → {current_high} {pos_names[high_pos]}",
                        "suggested_allocation": f"{current_low - 1} {pos_names[low_pos]} → {current_high + 1} {pos_names[high_pos]}"
                    })
                    break  # Only suggest one swap
        if position_suggestions:
            break
    
    # Sort overpriced players by priority score (highest first)
    overpriced_with_swaps = sorted(overpriced_with_swaps, key=lambda x: x["priority_score"], reverse=True)
    
    return {
        "overpriced_with_swaps": overpriced_with_swaps,
        "position_suggestions": position_suggestions,
        "avg_ppg_by_position": {
            1: round(avg_ppg_by_position.get(1, 0), 2),
            2: round(avg_ppg_by_position.get(2, 0), 2),
            3: round(avg_ppg_by_position.get(3, 0), 2),
            4: round(avg_ppg_by_position.get(4, 0), 2)
        }
    }