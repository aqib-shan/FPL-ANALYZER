import os
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report
import joblib

if os.path.exists("match_predictor_model.pkl"):
    print("Loading saved model...")
    model = joblib.load("match_predictor_model.pkl")
else:
    print("Training new model...")
    df = pd.read_csv("match_features.csv")

    feature_cols = [
        "home_avg_scored", "home_avg_conceded", "home_win_rate", "home_draw_rate",
        "away_avg_scored", "away_avg_conceded", "away_win_rate", "away_draw_rate"
    ]

    X = df[feature_cols]
    y = df["result"]

    def get_weight(season):
        if season >= 2024:
            return 1.0
        elif season >= 2023:
            return 0.8
        elif season >= 2020:
            return 0.6
        else:
            return 0.4

    sample_weights = df["season"].apply(get_weight)
    
    # Boost weight for draws to improve draw prediction
    draw_boost = 1.5
    sample_weights = sample_weights * df["result"].apply(lambda x: draw_boost if x == 1 else 1.0)

    X_train, X_test, y_train, y_test, w_train, w_test = train_test_split(
        X, y, sample_weights, test_size=0.2, random_state=42
    )

    model = RandomForestClassifier(n_estimators=150, max_depth=12, random_state=42, n_jobs=-1, 
                                   class_weight='balanced_subsample', min_samples_split=5)
    model.fit(X_train, y_train, sample_weight=w_train)

    y_pred = model.predict(X_test)

    print("Accuracy:", accuracy_score(y_test, y_pred))
    print("\nDetailed Report:")
    print(classification_report(y_test, y_pred, target_names=["Away Win", "Draw", "Home Win"]))

    joblib.dump(model, "match_predictor_model.pkl")
    print("Model saved to match_predictor_model.pkl")

feature_cols = [
    "home_avg_scored", "home_avg_conceded", "home_win_rate", "home_draw_rate",
    "away_avg_scored", "away_avg_conceded", "away_win_rate", "away_draw_rate"
]

feature_importance = pd.DataFrame({
    "feature": feature_cols,
    "importance": model.feature_importances_
}).sort_values("importance", ascending=False)

print("\nFeature Importance:")
print(feature_importance.to_string(index=False))