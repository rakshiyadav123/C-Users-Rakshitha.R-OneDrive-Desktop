# AI Claim Investigation Platform (educational prototype)

Fictional data only. Decision support: the investigator makes every final decision.

## Run
    pip install -r requirements.txt
    python generate_data.py      # creates data/policies.csv and data/claims.csv
    python engine.py             # prints top risky claims + the demo claim (score 75, HIGH)
    python test_engine.py        # the 4 test cases from slide 10
    streamlit run app.py         # opens the investigator dashboard

## Files
- generate_data.py : synthetic policies/claims, includes the slide 9 demo claim (C-DEMO)
- engine.py        : verification, rule engine (slide 7), IsolationForest anomaly model, reasons
- app.py           : Streamlit dashboard, ranked list, reasons, decisions, audit log
- extract.py       : optional OCR + field parsing (needs Tesseract installed)
- test_engine.py   : automated checks for the slide 10 table
