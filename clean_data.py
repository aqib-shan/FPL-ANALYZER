import pandas as pd
import requests

# ── Step 1: Load our combined CSV ─────────────────────────────────────────────
df = pd.read_csv("premier-league-matches.csv")

# Print every unique team name that appears as a home team
# We use home team only to avoid duplicates since every team plays home and away
all_teams = sorted(df["Home"].unique().tolist())
print(f"Total unique team names in CSV: {len(all_teams)}")
print("\nAll team names:")
for team in all_teams:
    print(f"  {team}")

# ── Step 2: Standardise team names ────────────────────────────────────────────
# This dictionary maps every variation to one consistent name
# The consistent name matches what the FPL API uses

name_map = {
    # Duplicates within the CSV itself
    "Ipswich":           "Ipswich Town",
    "Leicester":         "Leicester City",
    "Man United":        "Man Utd",
    "Newcastle":         "Newcastle Utd",
    "Nott'ham Forest":   "Nott'm Forest",
    "Sheffield United":  "Sheffield Utd",

    # Align our CSV names to match FPL API names
    "Leeds United":      "Leeds",
    "Manchester City":   "Man City",
    "Manchester Utd":    "Man Utd",
    "Newcastle Utd":     "Newcastle",
    "Tottenham":         "Spurs",
}

# Apply the mapping to both Home and Away columns
# .map() replaces values found in the dictionary, fillna keeps originals untouched
df["Home"] = df["Home"].map(name_map).fillna(df["Home"])
df["Away"] = df["Away"].map(name_map).fillna(df["Away"])

# Verify the duplicates are gone
all_teams_clean = sorted(df["Home"].unique().tolist())
print(f"\nAfter cleaning — unique team names: {len(all_teams_clean)}")
for team in all_teams_clean:
    print(f"  {team}")

# ── Step 3: Save the cleaned CSV ──────────────────────────────────────────────
df.to_csv("premier-league-matches.csv", index=False)
print("\nCleaned CSV saved!")

# ── Step 4: Check against FPL API team names ──────────────────────────────────
# Pull the current team names from the FPL API and compare
fpl_response = requests.get("https://fantasy.premierleague.com/api/bootstrap-static/")
fpl_data = fpl_response.json()
fpl_teams = [team["name"] for team in fpl_data["teams"]]

print("\nFPL API team names this season:")
for team in sorted(fpl_teams):
    print(f"  {team}")

# Check which FPL teams are NOT found in our CSV
print("\nFPL teams missing from our CSV (need adding to name_map):")
for team in sorted(fpl_teams):
    if team not in all_teams_clean:
        print(f"  MISSING: {team}")

print("\nDone — if nothing printed above as MISSING we are fully aligned!")