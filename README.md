# Cash Compass - small business cash-flow app
Stack: Python (Flask) · MongoDB · HTML / CSS / JavaScript.

    pip install -r requirements.txt
    python clean.py        # raw CSVs -> data_clean/ (+ data_quality_log.csv)
    python report.py       # -> output/report.md + output/cashflow_chart.png
    python app.py          # http://localhost:5000

Uses MongoDB at `MONGO_URI` (default mongodb://localhost:27017, database `cashflow`).
If no MongoDB is running it falls back to an in-memory stand-in so the demo still works (data resets on restart).
Assumptions: today = 2026-12-01 (`AS_OF`), opening bank balance $10,000 (`OPENING_BALANCE`).
