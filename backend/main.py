import math
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Dict, Optional
import yfinance as yf
import numpy as np

app = FastAPI(title="Avanza AI Co-pilot Backend")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["POST", "GET"],
    allow_headers=["*"],
)

class Holding(BaseModel):
    ticker: str
    name: str
    value_sek: float
    is_fund: bool = False

class UserProfile(BaseModel):
    max_single_stock_pct: float = 10.0
    max_sector_pct: float = 35.0

class TradeSimulationRequest(BaseModel):
    portfolio: List[Holding]
    target_ticker: str
    target_name: str
    buy_amount_sek: float
    profile: Optional[UserProfile] = UserProfile()

FUND_DATA: Dict[str, Dict] = {
    "Länsförsäkringar Global Index": {
        "sectors": {"Technology": 0.25, "Financial Services": 0.15, "Healthcare": 0.12, "Industrials": 0.11, "Consumer Cyclical": 0.10, "Other": 0.27},
        "holdings": {"NVDA": 0.048, "AAPL": 0.045, "MSFT": 0.042, "AMZN": 0.026, "META": 0.018, "GOOGL": 0.015}
    },
    "Avanza Zero": {
        "sectors": {"Industrials": 0.42, "Financial Services": 0.28, "Technology": 0.08, "Basic Materials": 0.08, "Other": 0.14},
        "holdings": {"ATCO-A.ST": 0.095, "INVE-B.ST": 0.092, "VOLV-B.ST": 0.088, "ASSA-B.ST": 0.065, "SEB-A.ST": 0.058}
    },
    "Spiltan Aktiefond Investmentbolag": {
        "sectors": {"Financial Services": 0.55, "Industrials": 0.30, "Technology": 0.05, "Other": 0.10},
        "holdings": {"INVE-B.ST": 0.28, "INDU-C.ST": 0.18, "LATO-B.ST": 0.11, "LUND-B.ST": 0.09}
    }
}

def get_fx_to_sek(currency: str) -> float:
    """Hämtar senaste giltiga växelkurs mot SEK från Yahoo Finance."""
    if not currency or currency.upper() == "SEK":
        return 1.0
    try:
        fx = yf.Ticker(f"{currency.upper()}SEK=X").history(period="5d")
        valid_fx = fx["Close"].dropna()
        if not valid_fx.empty:
            return float(valid_fx.iloc[-1])
    except Exception:
        pass
    return 1.0

def get_stock_metrics(ticker: str) -> Dict:
    """Hämtar sektor, 1-års volatilitet och aktuellt aktiepris i SEK."""
    stock = yf.Ticker(ticker)
    sector = "Unknown"
    currency = "SEK" if ticker.endswith(".ST") else "USD"

    try:
        info = stock.info or {}
        sector = info.get("sector", "Unknown")
        currency = info.get("currency", currency)
    except Exception:
        pass

    price_sek = None
    annual_vol = None
    try:
        hist = stock.history(period="1y")
        valid_closes = hist["Close"].dropna() if not hist.empty else None

        # 1. Hämta senaste realtids-/betalkurs först, fall tillbaka på gårsdagens stängning
        last_close = None
        if hasattr(stock, "fast_info") and stock.fast_info.get("lastPrice"):
            last_close = float(stock.fast_info["lastPrice"])
        elif valid_closes is not None and not valid_closes.empty:
            last_close = float(valid_closes.iloc[-1])

        # 2. Räkna 1-års volatilitet på historiken
        if valid_closes is not None and len(valid_closes) > 10:
            daily_returns = valid_closes.pct_change().dropna()
            annual_vol = float(np.std(daily_returns) * np.sqrt(252) * 100)

        # 3. Räkna om till SEK
        if last_close and not math.isnan(last_close):
            fx_rate = get_fx_to_sek(currency)
            price_sek = last_close * fx_rate
    except Exception as e:
        print(f"Fel vid prishämtning för {ticker}: {e}")

    return {
        "sector": sector,
        "annual_volatility_pct": round(annual_vol, 1) if annual_vol else None,
        "price_sek": price_sek if (price_sek and not math.isnan(price_sek)) else None
    }

@app.post("/analyze-trade")
def analyze_trade(req: TradeSimulationRequest):
    if req.buy_amount_sek <= 0:
        return {"status": "green", "headline": "Ingen data", "insights": ["Ange ett belopp större än 0 kr."]}

    target_metrics = get_stock_metrics(req.target_ticker)
    target_sector = target_metrics["sector"]
    target_vol = target_metrics["annual_volatility_pct"]
    price_sek = target_metrics["price_sek"]

    # Räkna ut floor(belopp / pris_i_sek) för hela aktier
    shares = None
    actual_buy_sek = req.buy_amount_sek
    if price_sek and price_sek > 0:
        shares = math.floor(req.buy_amount_sek / price_sek)
        actual_buy_sek = shares * price_sek

    current_total = sum(h.value_sek for h in req.portfolio)
    new_total = current_total + actual_buy_sek

    if shares == 0:
        return {
            "status": "yellow",
            "headline": f"⚠️ Beloppet räcker inte till 1 aktie ({round(price_sek)} kr/st)",
            "insights": [f"Du angav {round(req.buy_amount_sek)} kr men en aktie kostar ca {round(price_sek)} kr."]
        }

    # 1. Räkna nuvarande och ny sektorfördelning + indirekt fondöverlapp
    sector_before: Dict[str, float] = {}
    indirect_target_sek = 0.0
    direct_target_sek = 0.0
    overlapping_funds = []

    for h in req.portfolio:
        if h.is_fund and h.name in FUND_DATA:
            f_info = FUND_DATA[h.name]
            for sec, weight in f_info["sectors"].items():
                sector_before[sec] = sector_before.get(sec, 0.0) + h.value_sek * weight

            fund_weight_in_target = f_info["holdings"].get(req.target_ticker, 0.0)
            if fund_weight_in_target > 0:
                overlap_val = h.value_sek * fund_weight_in_target
                indirect_target_sek += overlap_val
                overlapping_funds.append(f"{h.name} (~{round(overlap_val)} kr)")
        else:
            m = get_stock_metrics(h.ticker)
            sec = m["sector"]
            sector_before[sec] = sector_before.get(sec, 0.0) + h.value_sek
            if h.ticker == req.target_ticker:
                direct_target_sek += h.value_sek

    sector_after = dict(sector_before)
    sector_after[target_sector] = sector_after.get(target_sector, 0.0) + actual_buy_sek

    sec_pct_before = round((sector_before.get(target_sector, 0.0) / current_total) * 100, 1) if current_total > 0 else 0.0
    sec_pct_after = round((sector_after.get(target_sector, 0.0) / new_total) * 100, 1)

    total_target_after_sek = direct_target_sek + indirect_target_sek + actual_buy_sek
    total_target_pct = round((total_target_after_sek / new_total) * 100, 1)

    # 2. Bygg insikter och bestäm risknivå (green / yellow / red)
    insights = []
    risk_score = 0

    if shares is not None:
        insights.append(f"Faktiskt köp: {shares} st aktier á ~{round(price_sek)} kr = {round(actual_buy_sek)} kr.")

    if target_sector != "Unknown":
        insights.append(f"Exponering mot {target_sector} ändras från {sec_pct_before}% till {sec_pct_after}%.")
        if sec_pct_after > req.profile.max_sector_pct:
            risk_score += 1

    existing_total_sek = direct_target_sek + indirect_target_sek
    if existing_total_sek > 0:
        if direct_target_sek > 0 and overlapping_funds:
            insights.append(
                f"Nuvarande ägande i {req.target_name}: {round(existing_total_sek)} kr "
                f"({round(direct_target_sek)} kr direkt + via {', '.join(overlapping_funds)})."
            )
            risk_score += 1
        elif direct_target_sek > 0:
            insights.append(f"Nuvarande direkt ägande i {req.target_name}: {round(direct_target_sek)} kr.")
        else:
            insights.append(f"Indirekt ägande: Du äger redan {req.target_name} via {', '.join(overlapping_funds)}.")
            risk_score += 1

    insights.append(f"Total vikt i {req.target_name} (direkt + fonder) blir {total_target_pct}% av portföljen.")
    if total_target_pct > req.profile.max_single_stock_pct:
        risk_score += 1

    if target_vol:
        insights.append(f"Historisk års-volatilitet för bolaget är {target_vol}%.")
        if target_vol > 45.0:
            risk_score += 1

    status = "green" if risk_score == 0 else ("yellow" if risk_score == 1 else "red")
    headline_map = {
        "green": f"🟢 Låg riskpåverkan: {req.target_name}",
        "yellow": f"🟡 Ökad koncentration: {req.target_name}",
        "red": f"🔴 Hög koncentrationsrisk: {req.target_name}"
    }

    return {
        "status": status,
        "headline": headline_map[status],
        "insights": insights
    }
