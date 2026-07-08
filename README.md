# ⚽ FPL Analyzer

An end-to-end Fantasy Premier League (FPL) analytics and player recommendation system built using Python and Machine Learning.

The project collects player data from the official FPL API, performs feature engineering, incorporates fixture difficulty, trains predictive models, and provides an interactive Streamlit dashboard for analyzing player performance.

---

## Features

- Fetches live Fantasy Premier League player data
- Cleans and preprocesses raw datasets
- Performs feature engineering on player statistics
- Integrates upcoming fixture difficulty
- Predicts player performance using Machine Learning
- Interactive Streamlit dashboard
- Backtesting framework for evaluating prediction accuracy

---

## Tech Stack

- Python
- Pandas
- NumPy
- Scikit-learn
- Streamlit
- Matplotlib
- Requests

---

## Project Structure

```
FPL-ANALYZER
│
├── app.py                     # Streamlit application
├── fetch_players.py           # Fetches player data
├── clean_data.py              # Data cleaning
├── feature_engineering.py     # Creates new features
├── extend_dataset.py          # Dataset enrichment
├── fixture_integration.py     # Fixture difficulty integration
├── backtest_model.py          # Model evaluation
├── match_features.csv         # Engineered dataset
└── pages/                     # Streamlit pages
```

---

## Installation

Clone the repository

```bash
git clone https://github.com/aqib-shan/FPL-ANALYZER.git
```

Move into the project

```bash
cd FPL-ANALYZER
```

Install dependencies

```bash
pip install -r requirements.txt
```

Run the application

```bash
streamlit run app.py
```

---

## Workflow

1. Fetch player data from the FPL API
2. Clean and preprocess data
3. Engineer useful player features
4. Merge fixture difficulty information
5. Train and evaluate prediction models
6. Display recommendations through the Streamlit interface

---

## Machine Learning

The prediction pipeline uses engineered player statistics together with fixture difficulty information to estimate future player performance.

Features include:

- Goals
- Assists
- Minutes played
- Expected attacking contribution
- Recent form
- Fixture difficulty
- Additional engineered statistics

---

## Future Improvements

- Live transfers recommendation
- Captaincy prediction
- Injury tracking
- Team optimization
- Expected Points (xP) prediction
- Price change forecasting

---

## Author

**Aqib Shan**

GitHub: https://github.com/aqib-shan
