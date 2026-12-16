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
```
---
## 📖 Så här använder du verktyget i vardagen

1. **Starta bakgrundsservern:** Se till att Python-servern körs lokalt (`uvicorn main:app --reload` i `backend/`-mappen).
2. **Synka dina innehav:** Besök **Min ekonomi → Innehav** på Avanza. Tillägget läser automatiskt av dina aktier och fonder och sparar dem lokalt i Chrome (`chrome.storage.local`).
3. **Simulera ett köp:** Öppna valfri aktie på Avanza och skriv in ett belopp i **Belopp i SEK**.
   * **Grön banner:** Köpet håller sig inom dina gränser för enskilt bolag och sektor.
   * **Gul banner:** Ökad koncentration eller fondöverlappning att vara uppmärksam på.
   * **Röd banner:** Hög koncentrationsrisk (t.ex. hög totalvikt, hög sektorexponering eller hög volatilitet).

---

## ⚙️ Anpassa riskgränser och fonder

Du kan enkelt ändra dina personliga gränsvärden och lägga till fler fonder i `backend/main.py`:

* **Ändra maxgränser för aktie och sektor:** Justera standardvärdena i `UserProfile`:
  ```python
  class UserProfile(BaseModel):
      max_single_stock_pct: float = 10.0  # Max % i ett enskilt bolag (inkl. fonder)
      max_sector_pct: float = 35.0        # Max % i en enskild sektor
