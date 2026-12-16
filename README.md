# Avanza AI Co-pilot 📈

Ett Chrome-tillägg med lokal Python-backend som analyserar dina aktieköp i realtid direkt i Avanzas orderläggare. Verktyget läser automatiskt av dina befintliga innehav, avslöjar dold överlappning via fonder och varnar för sektor- och bolagskoncentration innan du lägger din order.

---

## ✨ Funktioner

* **Realtidsanalys i orderläggaren:** Injicerar en risk- och portföljanalysruta direkt ovanför köpformuläret på Avanza så fort du skriver in ett köpbelopp.
* **Exakt andelsberäkning (`floor`):** Hämtar aktuell aktiekurs och växelkurs i realtid via Yahoo Finance (`yfinance`), räknar om beloppet i SEK till faktiskt antal hela aktier (`math.floor(belopp / pris_sek)`) och baserar hela riskkalkylen på det verkliga ordervärdet.
* **Dold fondöverlappning:** Räknar samman ditt direkta aktieägande med indirekt exponering genom fonder (t.ex. *Länsförsäkringar Global Index*, *Avanza Zero* och *Spiltan Aktiefond Investmentbolag*).
* **Sektor- och koncentrationskontroll:** Visar hur portföljens sektorexponering och enskilda bolagsvikter förändras före och efter köpet, tillsammans med historisk 1-års volatilitet.
* **Integritet i fokus:** All portföljdata läses av lokalt i webbläsaren och analyseras på din egen maskin (`127.0.0.1:8000`) utan externa databaser eller API-nycklar.

---

## 🏗️ Arkitektur

```text
Avanza-project-test/
├── backend/
│   ├── main.py              # FastAPI-server, yfinance-integration & riskmotor
│   └── requirements.txt     # Python-beroenden (fastapi, uvicorn, yfinance, numpy)
└── extension/
    ├── manifest.json        # Chrome Extension Manifest V3
    └── content.js           # DOM-avläsning av innehav/order & UI-injektion
