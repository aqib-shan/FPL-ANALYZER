import pandas as pd

# ── Step 1: Load the cleaned CSV ──────────────────────────────────────────────
df = pd.read_csv("premier-league-matches.csv")

# Convert Date to datetime so we can sort chronologically
df["Date"] = pd.to_datetime(df["Date"])

# Sort oldest to newest — important because we look backwards from each match
df = df.sort_values("Date").reset_index(drop=True)

print(f"Loaded {len(df)} matches")
print(f"Date range: {df['Date'].min()} to {df['Date'].max()}")

# ── Step 2: Function to get a team's stats from their last N matches ──────────
# For every match we look backwards and calculate what that team's form looked like
# going INTO that match — never including the match itself (no data leakage)

def get_team_stats(team, date, df, n=5, home_only=False, away_only=False):
    
    # Get all finished matches involving this team before this date
    past = df[
        ((df["Home"] == team) | (df["Away"] == team)) &
        (df["Date"] < date)
    ].tail(n)

    if len(past) == 0:
        return None

    goals_scored = []
    goals_conceded = []
    wins = 0
    draws = 0

    for _, row in past.iterrows():
        if row["Home"] == team:
            goals_scored.append(row["HomeGoals"])
            goals_conceded.append(row["AwayGoals"])
            if row["FTR"] == "H":
                wins += 1
            elif row["FTR"] == "D":
                draws += 1
        else:
            goals_scored.append(row["AwayGoals"])
            goals_conceded.append(row["HomeGoals"])
            if row["FTR"] == "A":
                wins += 1
            elif row["FTR"] == "D":
                draws += 1

    return {
        "avg_scored":   sum(goals_scored) / len(goals_scored),
        "avg_conceded": sum(goals_conceded) / len(goals_conceded),
        "win_rate":     wins / len(past),
        "draw_rate":    draws / len(past),
        "games_played": len(past)
    }

# Test it — get Arsenal's stats going into a random recent match
test_stats = get_team_stats("Arsenal", pd.Timestamp("2025-01-01"), df)
print("\nArsenal stats going into 2025-01-01:")
print(test_stats)


# ── Step 3: Build features for every match ────────────────────────────────────
# We loop through every match and calculate both teams' stats going into it
# This creates our training dataset for the Random Forest

rows = []

for i, match in df.iterrows():
    home_team = match["Home"]
    away_team = match["Away"]
    date = match["Date"]

    home_stats = get_team_stats(home_team, date, df, n=5)
    away_stats = get_team_stats(away_team, date, df, n=5)

    # Skip matches where either team has no prior history
    # This mainly removes the very first matches in 1992
    if home_stats is None or away_stats is None:
        continue

    # Map result to number: 2=home win, 1=draw, 0=away win
    if match["FTR"] == "H":
        result = 2
    elif match["FTR"] == "D":
        result = 1
    else:
        result = 0

    rows.append({
        "home_avg_scored":    home_stats["avg_scored"],
        "home_avg_conceded":  home_stats["avg_conceded"],
        "home_win_rate":      home_stats["win_rate"],
        "home_draw_rate":     home_stats["draw_rate"],
        "away_avg_scored":    away_stats["avg_scored"],
        "away_avg_conceded":  away_stats["avg_conceded"],
        "away_win_rate":      away_stats["win_rate"],
        "away_draw_rate":     away_stats["draw_rate"],
        "result":             result,
        "season":             match["Season_End_Year"]
    })

    # Print progress every 1000 matches so we know its working
    if i % 1000 == 0:
        print(f"Processed {i} / {len(df)} matches...")

features_df = pd.DataFrame(rows)
print(f"\nFeature dataset ready: {len(features_df)} matches")
print(features_df.head(3))

# ── Step 4: Save the feature dataset ──────────────────────────────────────────
features_df.to_csv("match_features.csv", index=False)
print("Saved as match_features.csv!")