import numpy as np
import pandas as pd
from scipy.stats import poisson
import joblib
import requests

model = joblib.load("match_predictor_model.pkl")

FPL_URL = "https://fantasy.premierleague.com/api/bootstrap-static/"
FIXTURES_URL = "https://fantasy.premierleague.com/api/fixtures/"

def get_fpl_data():
    response = requests.get(FPL_URL)
    data = response.json()
    return data

def get_current_season_stats(data, exclude_last_n_gameweeks=0):
    response = requests.get(FIXTURES_URL)
    fixtures = response.json()
    
    teams = {team["id"]: team["name"] for team in data["teams"]}
    
    completed = [f for f in fixtures if f["finished"] == True]
    completed = sorted(completed, key=lambda x: x["event"])
    
    if exclude_last_n_gameweeks > 0:
        all_gameweeks = sorted(set(f["event"] for f in completed))
        cutoff_gameweek = all_gameweeks[-exclude_last_n_gameweeks]
        completed = [f for f in completed if f["event"] < cutoff_gameweek]
        print(f"Backtesting mode: using data up to gameweek {cutoff_gameweek - 1}")
        print(f"Predicting gameweek {cutoff_gameweek} onwards")
    
    team_goals_scored = {name: [] for name in teams.values()}
    team_goals_conceded = {name: [] for name in teams.values()}
    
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

def get_excluded_gameweek_fixtures(data, exclude_last_n_gameweeks=1):
    response = requests.get(FIXTURES_URL)
    fixtures = response.json()
    
    teams = {team["id"]: team["name"] for team in data["teams"]}
    
    completed = [f for f in fixtures if f["finished"] == True]
    completed = sorted(completed, key=lambda x: x["event"])
    
    all_gameweeks = sorted(set(f["event"] for f in completed))
    cutoff_gameweek = all_gameweeks[-exclude_last_n_gameweeks]
    
    excluded = [f for f in completed if f["event"] >= cutoff_gameweek]
    
    result = []
    for match in excluded:
        result.append({
            "gameweek": match["event"],
            "home_team": teams[match["team_h"]],
            "away_team": teams[match["team_a"]],
            "actual_home_score": match["team_h_score"],
            "actual_away_score": match["team_a_score"],
            "actual_result": "H" if match["team_h_score"] > match["team_a_score"] else "D" if match["team_h_score"] == match["team_a_score"] else "A"
        })
    
    return result, cutoff_gameweek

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
    
    return home_xg, away_xg

def calculate_scoreline_probabilities(home_xg, away_xg, max_goals=5):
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
    
    final_home_prob = round((home_win_prob * 0.45) + (rf_home_prob * 0.55), 1)
    final_draw_prob = round((draw_prob * 0.45) + (rf_draw_prob * 0.55), 1)
    final_away_prob = round((away_win_prob * 0.45) + (rf_away_prob * 0.55), 1)
    
    total = final_home_prob + final_draw_prob + final_away_prob
    final_home_prob = round((final_home_prob / total) * 100, 1)
    final_draw_prob = round((final_draw_prob / total) * 100, 1)
    final_away_prob = round((final_away_prob / total) * 100, 1)
    
    return {
        "home_team": home_team,
        "away_team": away_team,
        "home_xg": home_xg,
        "away_xg": away_xg,
        "most_likely_scoreline": f"{most_likely[0]}-{most_likely[1]}",
        "home_win_prob": final_home_prob,
        "draw_prob": final_draw_prob,
        "away_win_prob": final_away_prob
    }

if __name__ == "__main__":
    print("Fetching FPL data...")
    data = get_fpl_data()
    
    print("\n--- BACKTEST MODE ---")
    print("Excluding last 1 gameweek from training data...")
    
    team_stats, _ = get_current_season_stats(data, exclude_last_n_gameweeks=1)
    actual_fixtures, cutoff_gw = get_excluded_gameweek_fixtures(data, exclude_last_n_gameweeks=2)
    
    correct_result = 0
    correct_scoreline = 0
    total = len(actual_fixtures)
    
    print(f"\nPredicting {total} matches from gameweek {cutoff_gw}...\n")
    
    for fixture in actual_fixtures:
        home = fixture["home_team"]
        away = fixture["away_team"]
        actual_result = fixture["actual_result"]
        actual_score = f"{fixture['actual_home_score']}-{fixture['actual_away_score']}"
        
        try:
            prediction = predict_match(home, away, team_stats)
            
            probs = {
                "H": prediction["home_win_prob"],
                "D": prediction["draw_prob"],
                "A": prediction["away_win_prob"]
            }
            predicted_result = max(probs, key=probs.get)
            predicted_score = prediction["most_likely_scoreline"]
            
            result_correct = predicted_result == actual_result
            score_correct = predicted_score == actual_score
            
            if result_correct:
                correct_result += 1
            if score_correct:
                correct_scoreline += 1
            
            status = "✓" if result_correct else "✗"
            print(f"{status} GW{fixture['gameweek']}: {home} vs {away}")
            print(f"   Predicted: {predicted_score} ({prediction['home_win_prob']}% H | {prediction['draw_prob']}% D | {prediction['away_win_prob']}% A)")
            print(f"   Actual:    {actual_score} ({actual_result})")
            print()
        
        except KeyError as e:
            print(f"Skipped {home} vs {away} — team name mismatch: {e}")
    
    print("--- BACKTEST RESULTS ---")
    print(f"Correct Results: {correct_result}/{total} ({round(correct_result/total*100, 1)}%)")
    print(f"Correct Scorelines: {correct_scoreline}/{total} ({round(correct_scoreline/total*100, 1)}%)")
