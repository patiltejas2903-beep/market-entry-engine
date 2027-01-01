import csv
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

app = FastAPI(title="Market Entry Engine")
ROOT = Path(__file__).parent

class Inputs(BaseModel):
    price: float = Field(300, gt=0)        # Rs per patient per month
    ceiling: float = Field(0, ge=0)        # same unit; 0 = not entered
    treated_pct: float = Field(50, ge=0, le=100)
    share_pct: float = Field(3, ge=0, le=100)
    margin_pct: float = Field(60, ge=0, le=100)
    reps: int = Field(6, ge=0)
    rep_cost: float = Field(60000, ge=0)   # Rs per month
    launch_cost: float = Field(5000000, ge=0)
    w_demand: float = Field(50, ge=0)
    w_access: float = Field(25, ge=0)
    w_competition: float = Field(25, ge=0)

def load():
    with open(ROOT / "districts.csv") as f:
        return [{k: v if k == "district" else float(v) for k, v in r.items()}
                for r in csv.DictReader(f)]

def finance(d, p):
    patients = d["population"] * d["prevalence_pct"] / 100
    revenue = patients * p.treated_pct/100 * p.share_pct/100 * p.price * 12
    profit = revenue * p.margin_pct/100 - p.reps * p.rep_cost * 12
    months = p.launch_cost / profit * 12 if profit > 0 else None
    return {"patients": patients, "revenue": revenue, "profit": profit, "breakeven": months}

def scale(values):
    lo, hi = min(values), max(values)
    return [(v - lo) / (hi - lo) if hi > lo else 0.5 for v in values]

def rank(p):
    rows = load()
    fin = [finance(d, p) for d in rows]
    demand = scale([f["patients"] for f in fin])
    access = scale([d["pharmacies"] / f["patients"] for d, f in zip(rows, fin)])
    comp = scale([-d["competitors"] for d in rows])
    total = (p.w_demand + p.w_access + p.w_competition) or 1
    out = []
    for d, f, a, b, c in zip(rows, fin, demand, access, comp):
        score = 100 * (p.w_demand*a + p.w_access*b + p.w_competition*c) / total
        out.append({**d, **f, "score": round(score, 1)})
    return sorted(out, key=lambda r: -r["score"])

@app.post("/api/analyse")
def analyse(p: Inputs):
    rows = rank(p)
    top = rows[0]
    raw = next(d for d in load() if d["district"] == top["district"])
    sens = []
    for key, label in [("price","Price"),("share_pct","Market share"),
                       ("treated_pct","Treatment rate"),("rep_cost","Rep cost")]:
        lo, hi = [finance(raw, p.model_copy(update={key: getattr(p, key)*m}))["profit"]
                  for m in (0.8, 1.2)]
        sens.append({"label": label, "low": lo, "high": hi,
                     "flips": min(lo, hi) <= 0 < top["profit"] or max(lo, hi) > 0 >= top["profit"]})
    risk = max(sens, key=lambda s: abs(s["high"] - s["low"]))
    richest = max(rows, key=lambda r: r["profit"])
    memo = (f"Launch first in {top['district']} (score {top['score']}/100). "
            f"Estimated annual profit: Rs {top['profit']/1e5:,.1f} lakh. "
            + (f"Launch cost is recovered in {top['breakeven']:.0f} months. " if top["breakeven"] is not None
               else "It does not break even on these assumptions. ")
            + f"The most sensitive assumption tested is {risk['label'].lower()}. ")
    if richest["district"] != top["district"]:
        memo += f"Note: {richest['district']} earns more profit but scores lower."
    price_flag = ("No ceiling price entered. Check the NPPA list." if not p.ceiling
                  else "Price is above the ceiling you entered." if p.price > p.ceiling
                  else "Price is within the ceiling you entered.")
    return {"rows": rows, "sensitivity": sens, "memo": memo, "price_flag": price_flag}

@app.get("/")
def home():
    return FileResponse(ROOT.parent / "frontend" / "index.html")
