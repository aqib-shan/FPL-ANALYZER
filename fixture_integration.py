import requests
import joblib
import pandas as pd
from predict_match import predict_match, get_fpl_data, get_current_season_stats, get_gameweek_predictions

FPL_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"

def get_prediction_adjustments(data, team_stats):
    predictions = get_gameweek_predictions(data, team_stats)
    
    adjustments = {}
    
    for p in predictions:
        home_team = p["home_team"]
        away_team = p["away_team"]
        home_xg = p["home_xg"]
        away_xg = p["away_xg"]
        confidence = p["confidence"]
        home_win_prob = p["home_win_prob"]
        away_win_prob = p["away_win_prob"]
        
        confidence_multiplier = {"HIGH": 1.0, "MEDIUM": 0.6, "LOW": 0.3}[confidence]
        
        home_result_boost = round(((home_win_prob - 33) / 67) * confidence_multiplier, 3)
        away_result_boost = round(((away_win_prob - 33) / 67) * confidence_multiplier, 3)
        
        high_scoring = (home_xg + away_xg) > 2.5
        
        adjustments[home_team] = {
            "result_boost": home_result_boost,
            "attacker_boost": round(min(home_xg / 2.0, 0.5), 3) if high_scoring else 0.0,
            "defender_penalty": round(min(away_xg / 2.0, 0.5), 3) * -1,
            "confidence": confidence
        }
        
        adjustments[away_team] = {
            "result_boost": away_result_boost,
            "attacker_boost": round(min(away_xg / 2.0, 0.5), 3) if high_scoring else 0.0,
            "defender_penalty": round(min(home_xg / 2.0, 0.5), 3) * -1,
            "confidence": confidence
        }
    
    return adjustments

def apply_prediction_to_player(player_rating, player_team, player_position, adjustments):
    if player_team not in adjustments:
        return player_rating
    
    team_adjustment = adjustments[player_team]
    result_boost = team_adjustment["result_boost"]
    attacker_boost = team_adjustment["attacker_boost"]
    defender_penalty = team_adjustment["defender_penalty"]
    
    fixture_adjustment = 0.0
    
    if player_position == "GK":
        fixture_adjustment = (result_boost * 0.5) + defender_penalty
    elif player_position == "DEF":
        fixture_adjustment = (result_boost * 0.6) + defender_penalty
    elif player_position == "MID":
        fixture_adjustment = (result_boost * 0.8) + (attacker_boost * 0.5)
    elif player_position == "FWD":
        fixture_adjustment = (result_boost * 0.7) + attacker_boost
    
    fixture_adjustment = max(min(fixture_adjustment, 0.8), -0.8)
    
    adjusted_rating = round(player_rating + fixture_adjustment, 3)
    adjusted_rating = max(min(adjusted_rating, 10.0), 0.0)
    
    return adjusted_rating

if __name__ == "__main__":
    print("Fetching FPL data...")
    data = get_fpl_data()
    
    print("Calculating team stats...")
    team_stats, _ = get_current_season_stats(data)
    
    print("Getting prediction adjustments...")
    adjustments = get_prediction_adjustments(data, team_stats)
    
    print("\nSample adjustments for upcoming gameweek:\n")
    for team, adj in adjustments.items():
        print(f"{team}")
        print(f"   Result Boost: {adj['result_boost']}")
        print(f"   Attacker Boost: {adj['attacker_boost']}")
        print(f"   Defender Penalty: {adj['defender_penalty']}")
        print(f"   Confidence: {adj['confidence']}")
        print()
    
    print("Testing player adjustment...")
    test_cases = [
        {"name": "Man City FWD", "team": "Man City", "position": "FWD", "rating": 7.2},
        {"name": "Newcastle DEF", "team": "Newcastle Utd", "position": "DEF", "rating": 6.5},
        {"name": "Arsenal MID", "team": "Arsenal", "position": "MID", "rating": 7.8},
    ]
    
    for case in test_cases:
        adjusted = apply_prediction_to_player(
            case["rating"], case["team"], case["position"], adjustments
        )
        print(f"{case['name']}: {case['rating']} → {adjusted}")