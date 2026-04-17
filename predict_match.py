import numpy as np
import pandas as pd
from scipy.stats import poisson
import joblib
import requests

model = joblib.load("match_predictor_model.pkl")

FPL_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"

def get_fpl_data():
    response = requests.get(FPL_URL)
    data = response.json()
    return data

FIXTURES_URL = "https://fantasy.premierleague.com/api/fixtures/"

def get_current_season_stats(data):
    response = requests.get(FIXTURES_URL)
    fixtures = response.json()
    
    teams = {team["id"]: team["name"] for team in data["teams"]}
    
    team_goals_scored = {name: [] for name in teams.values()}
    team_goals_conceded = {name: [] for name in teams.values()}
    
    completed = [f for f in fixtures if f["finished"] == True]
    completed = sorted(completed, key=lambda x: x["event"])
    
    for match in completed:
        home_name = teams[match["team_h"]]
        away_name = teams[match["team_a"]]
        home_score = match["team_h_score"]
        away_score = match["team_a_score"]
        
        team_goals_scored[home_name].append(home_score)
        team_goals_conceded[home_name].append(away_score)
        team_goals_scored[away_name].append(away_score)
        team_goals_conceded[away_name].append(home_score)
    
    team_stats = {}
    for team_name in teams.values():
        scored = team_goals_scored[team_name]
        conceded = team_goals_conceded[team_name]
        
        last5_scored = scored[-5:] if len(scored) >= 5 else scored
        last5_conceded = conceded[-5:] if len(conceded) >= 5 else conceded
        
        team_stats[team_name] = {
            "avg_scored": round(sum(last5_scored) / len(last5_scored), 3) if last5_scored else 1.0,
            "avg_conceded": round(sum(last5_conceded) / len(last5_conceded), 3) if last5_conceded else 1.0,
            "all_scored": scored,
            "all_conceded": conceded
        }
    
    return team_stats, completed

def calculate_expected_goals(home_team, away_team, team_stats):
    home_attack = team_stats[home_team]["avg_scored"]
    home_defence = team_stats[home_team]["avg_conceded"]
    away_attack = team_stats[away_team]["avg_scored"]
    away_defence = team_stats[away_team]["avg_conceded"]
    
    league_avg_scored = sum(
        team_stats[t]["avg_scored"] for t in team_stats
    ) / len(team_stats)
    
    home_attack_strength = home_attack / league_avg_scored
    away_attack_strength = away_attack / league_avg_scored
    home_defence_weakness = home_defence / league_avg_scored
    away_defence_weakness = away_defence / league_avg_scored
    
    home_xg = round(home_attack_strength * away_defence_weakness * league_avg_scored * 1.1, 3)
    away_xg = round(away_attack_strength * home_defence_weakness * league_avg_scored, 3)

    # More lenient caps to allow draws to be predicted
    home_xg = min(home_xg, 4.0)
    away_xg = min(away_xg, 4.0)
    
    return home_xg, away_xg
    
    return home_xg, away_xg

def calculate_scoreline_probabilities(home_xg, away_xg, max_goals=6):
    scorelines = {}
    
    for home_goals in range(max_goals + 1):
        for away_goals in range(max_goals + 1):
            prob = poisson.pmf(home_goals, home_xg) * poisson.pmf(away_goals, away_xg)
            scorelines[(home_goals, away_goals)] = round(prob, 4)
    
    home_win_prob = sum(v for (h, a), v in scorelines.items() if h > a)
    draw_prob = sum(v for (h, a), v in scorelines.items() if h == a)
    away_win_prob = sum(v for (h, a), v in scorelines.items() if a > h)
    
    total = home_win_prob + draw_prob + away_win_prob
    home_win_prob = round((home_win_prob / total) * 100, 1)
    draw_prob = round((draw_prob / total) * 100, 1)
    away_win_prob = round((away_win_prob / total) * 100, 1)
    
    most_likely = max(scorelines, key=scorelines.get)
    
    return home_win_prob, draw_prob, away_win_prob, most_likely, scorelines

def calculate_confidence(home_win_prob, draw_prob, away_win_prob, team_stats, home_team, away_team):
    probs = sorted([home_win_prob, draw_prob, away_win_prob], reverse=True)
    gap = probs[0] - probs[1]
    
    home_games = len(team_stats[home_team]["all_scored"])
    away_games = len(team_stats[away_team]["all_scored"])
    min_games = min(home_games, away_games)
    
    derby_pairs = [
        {"Man Utd", "Man City"},
        {"Arsenal", "Spurs"},
        {"Liverpool", "Everton"},
        {"Chelsea", "Arsenal"},
        {"Man City", "Liverpool"},
        {"Newcastle Utd", "Sunderland"}
    ]
    
    is_derby = any(
        {home_team, away_team} == pair for pair in derby_pairs
    )
    
    if gap >= 25 and min_games >= 10 and not is_derby:
        confidence = "HIGH"
    elif gap >= 12 and min_games >= 6:
        confidence = "MEDIUM"
    else:
        confidence = "LOW"
    
    if is_derby:
        if confidence == "HIGH":
            confidence = "MEDIUM"
        elif confidence == "MEDIUM":
            confidence = "LOW"
    
    confidence_score = round(gap * (min_games / 20), 2)
    
    return confidence, confidence_score

def predict_match(home_team, away_team, team_stats):
    home_xg, away_xg = calculate_expected_goals(home_team, away_team, team_stats)
    
    home_win_prob, draw_prob, away_win_prob, most_likely, scorelines = calculate_scoreline_probabilities(home_xg, away_xg)
    
    home_stats = team_stats[home_team]
    away_stats = team_stats[away_team]
    
    home_all_scored = home_stats["all_scored"]
    away_all_scored = away_stats["all_scored"]
    home_all_conceded = home_stats["all_conceded"]
    away_all_conceded = away_stats["all_conceded"]
    
    def win_rate(scored, conceded):
        if len(scored) == 0:
            return 0.0
        wins = sum(1 for s, c in zip(scored, conceded) if s > c)
        return round(wins / len(scored), 3)
    
    def draw_rate(scored, conceded):
        if len(scored) == 0:
            return 0.0
        draws = sum(1 for s, c in zip(scored, conceded) if s == c)
        return round(draws / len(scored), 3)
    
    last5_home_scored = home_all_scored[-5:] if len(home_all_scored) >= 5 else home_all_scored
    last5_home_conceded = home_all_conceded[-5:] if len(home_all_conceded) >= 5 else home_all_conceded
    last5_away_scored = away_all_scored[-5:] if len(away_all_scored) >= 5 else away_all_scored
    last5_away_conceded = away_all_conceded[-5:] if len(away_all_conceded) >= 5 else away_all_conceded
    
    features = pd.DataFrame([{
        "home_avg_scored": sum(last5_home_scored) / len(last5_home_scored) if last5_home_scored else 1.0,
        "home_avg_conceded": sum(last5_home_conceded) / len(last5_home_conceded) if last5_home_conceded else 1.0,
        "home_win_rate": win_rate(home_all_scored, home_all_conceded),
        "home_draw_rate": draw_rate(home_all_scored, home_all_conceded),
        "away_avg_scored": sum(last5_away_scored) / len(last5_away_scored) if last5_away_scored else 1.0,
        "away_avg_conceded": sum(last5_away_conceded) / len(last5_away_conceded) if last5_away_conceded else 1.0,
        "away_win_rate": win_rate(away_all_scored, away_all_conceded),
        "away_draw_rate": draw_rate(away_all_scored, away_all_conceded)
    }])
    
    rf_probs = model.predict_proba(features)[0]
    rf_away_prob = round(rf_probs[0] * 100, 1)
    rf_draw_prob = round(rf_probs[1] * 100, 1)
    rf_home_prob = round(rf_probs[2] * 100, 1)
    
    # Improved blend: 60% Poisson (better at draws), 40% RF (better at wins)
    # Boost draw probability to prevent underestimation
    draw_boost = 1.3
    
    final_home_prob = round((home_win_prob * 0.60) + (rf_home_prob * 0.40), 1)
    final_draw_prob = round(((draw_prob * draw_boost) * 0.60) + (rf_draw_prob * 0.40), 1)
    final_away_prob = round((away_win_prob * 0.60) + (rf_away_prob * 0.40), 1)
    
    total = final_home_prob + final_draw_prob + final_away_prob
    final_home_prob = round((final_home_prob / total) * 100, 1)
    final_draw_prob = round((final_draw_prob / total) * 100, 1)
    final_away_prob = round((final_away_prob / total) * 100, 1)
    
    confidence, confidence_score = calculate_confidence(
        final_home_prob, final_draw_prob, final_away_prob,
        team_stats, home_team, away_team
    )
    
    return {
        "home_team": home_team,
        "away_team": away_team,
        "home_xg": home_xg,
        "away_xg": away_xg,
        "most_likely_scoreline": f"{most_likely[0]}-{most_likely[1]}",
        "home_win_prob": final_home_prob,
        "draw_prob": final_draw_prob,
        "away_win_prob": final_away_prob,
        "confidence": confidence,
        "confidence_score": confidence_score
    }

def get_gameweek_predictions(data, team_stats):
    response = requests.get(FIXTURES_URL)
    fixtures = response.json()
    
    teams = {team["id"]: team["name"] for team in data["teams"]}
    
    upcoming = [f for f in fixtures if f["finished"] == False and f["event"] is not None]
    upcoming = sorted(upcoming, key=lambda x: x["event"])
    
    if not upcoming:
        print("No upcoming fixtures found")
        return []
    
    next_gw = upcoming[0]["event"]
    next_gw_fixtures = [f for f in upcoming if f["event"] == next_gw]
    
    predictions = []
    
    for fixture in next_gw_fixtures:
        home = teams[fixture["team_h"]]
        away = teams[fixture["team_a"]]
        
        try:
            prediction = predict_match(home, away, team_stats)
            predictions.append(prediction)
        except KeyError as e:
            print(f"Skipped {home} vs {away} — {e}")
    
    predictions = sorted(predictions, key=lambda x: x["confidence_score"], reverse=True)
    
    if predictions:
        predictions[0]["banker"] = True
        for p in predictions[1:]:
            p["banker"] = False
    
    return predictions

if __name__ == "__main__":
    print("Fetching FPL data...")
    data = get_fpl_data()
    
    print("Calculating current season stats...")
    team_stats, _ = get_current_season_stats(data)
    
    print("\nFetching gameweek predictions...\n")
    predictions = get_gameweek_predictions(data, team_stats)
    
    for p in predictions:
        banker_tag = " *** BANKER ***" if p["banker"] else ""
        print(f"{p['home_team']} vs {p['away_team']}{banker_tag}")
        print(f"   Expected Goals: {p['home_xg']} - {p['away_xg']}")
        print(f"   Predicted Score: {p['most_likely_scoreline']}")
        print(f"   Home Win: {p['home_win_prob']}% | Draw: {p['draw_prob']}% | Away Win: {p['away_win_prob']}%")
        print(f"   Confidence: {p['confidence']}")
        print()
