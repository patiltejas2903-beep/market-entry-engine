# Pharma Market Entry Decision Engine
Ranks districts for a product launch. Stack: FastAPI, React, Plotly, CSV data.

## Run
    cd backend
    pip install -r requirements.txt
    uvicorn main:app --reload
Open http://127.0.0.1:8000 (internet needed for the chart and React libraries).

## Edit
- Data: backend/districts.csv (current values are MADE UP)
- Formulas and memo: backend/main.py
- Screen: frontend/index.html
