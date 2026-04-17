import requests
import pandas as pd
from io import StringIO

# ── Step 1: Load your existing Kaggle CSV ──────────────────────────────────────
# Make sure this file is in your fpl_analyzer folder
existing_df = pd.read_csv("premier-league-matches.csv")
print(f"Existing dataset: {len(existing_df)} rows")
print(f"Seasons covered: {existing_df['Season_End_Year'].min()} to {existing_df['Season_End_Year'].max()}")

# ── Step 2: Define a helper function to fetch and clean each season ───────────
# We reuse the same logic for both seasons so we don't repeat ourselves

def fetch_and_clean_season(url, season_end_year):
    response = requests.get(url)

    # football-data.co.uk sometimes has trailing commas making empty columns
    # so we drop any columns that are entirely empty
    raw = pd.read_csv(StringIO(response.text))
    raw = raw.dropna(axis=1, how="all")

    print(f"\nSeason {season_end_year} raw columns: {raw.columns.tolist()}")
    print(f"Season {season_end_year} rows fetched: {len(raw)}")

    # Rename columns to match our existing Kaggle format
    raw = raw.rename(columns={
        "HomeTeam": "Home",
        "AwayTeam": "Away",
        "FTHG": "HomeGoals",   # Full Time Home Goals
        "FTAG": "AwayGoals",   # Full Time Away Goals
        "FTR": "FTR",
        "Date": "Date"
    })

    # Add the season year
    raw["Season_End_Year"] = season_end_year

    # Convert Date to datetime — football-data uses DD/MM/YY format
    raw["Date"] = pd.to_datetime(raw["Date"], dayfirst=True)
    raw = raw.sort_values("Date").reset_index(drop=True)

    # Drop any rows where HomeGoals or AwayGoals are missing
    # This handles 2024-25 where future fixtures have no scores yet
    raw = raw.dropna(subset=["HomeGoals", "AwayGoals"])
    raw["HomeGoals"] = raw["HomeGoals"].astype(int)
    raw["AwayGoals"] = raw["AwayGoals"].astype(int)

    # Assign gameweek numbers — 10 matches per gameweek in PL
    raw["Wk"] = (raw.index // 10) + 1

    # Keep only the columns we need
    cols_to_keep = ["Season_End_Year", "Wk", "Date", "Home", "HomeGoals", "AwayGoals", "Away", "FTR"]
    raw = raw[cols_to_keep]

    # Convert Date back to string to match original CSV
    raw["Date"] = raw["Date"].dt.strftime("%Y-%m-%d")

    print(f"Cleaned season {season_end_year}: {len(raw)} completed matches kept")
    return raw

# ── Step 3: Fetch both new seasons ────────────────────────────────────────────
data_2324 = fetch_and_clean_season(
    "https://www.football-data.co.uk/mmz4281/2324/E0.csv",
    season_end_year=2024
)

data_2425 = fetch_and_clean_season(
    "https://www.football-data.co.uk/mmz4281/2425/E0.csv",
    season_end_year=2025
)

print(f"\nSample 2023-24 rows:")
print(data_2324.head(3))
print(f"\nSample 2024-25 rows:")
print(data_2425.head(3))

# ── Step 4: Combine all three dataframes ──────────────────────────────────────
combined_df = pd.concat([existing_df, data_2324, data_2425], ignore_index=True)

print(f"\nCombined dataset: {len(combined_df)} rows")
print(f"Seasons now covered: {combined_df['Season_End_Year'].min()} to {combined_df['Season_End_Year'].max()}")

combined_df.to_csv("premier-league-matches.csv", index=False)
print("\nSaved! Your CSV now includes 1993 through 2024-25 (all completed matches).")