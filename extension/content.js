console.log("🟢 Avanza Co-pilot laddad!");

let debounceTimer = null;

function guessTicker(stockName) {
  const clean = stockName.trim();
  const map = {
    "NVIDIA": "NVDA",
    "Apple": "AAPL",
    "Microsoft": "MSFT",
    "Alphabet": "GOOGL",
    "Amazon": "AMZN",
    "Tesla": "TSLA",
    "Meta": "META",
    "Volvo B": "VOLV-B.ST",
    "Volvo A": "VOLV-A.ST",
    "Investor B": "INVE-B.ST",
    "Investor A": "INVE-A.ST",
    "Ericsson B": "ERIC-B.ST",
    "Saab B": "SAAB-B.ST",
    "Atlas Copco A": "ATCO-A.ST",
    "Atlas Copco B": "ATCO-B.ST",
    "Evolution": "EVO.ST",
    "SEB A": "SEB-A.ST",
    "Handelsbanken A": "SHB-A.ST",
    "Swedbank A": "SWED-A.ST",
    "NIBE Industrier B": "NIBE-B.ST",
    "Hexagon B": "HEXA-B.ST"
  };

  for (const [key, val] of Object.entries(map)) {
    if (clean.toLowerCase().includes(key.toLowerCase())) return val;
  }

  const swedishShareMatch = clean.match(/^([A-ZÅÄÖ]{2,6})\s+([AB])$/i);
  if (swedishShareMatch) {
    return `${swedishShareMatch[1].toUpperCase()}-${swedishShareMatch[2].toUpperCase()}.ST`;
  }

  return clean.split(" ")[0].toUpperCase();
}

function scrapeAndSavePortfolio() {
  const rows = document.querySelectorAll('tr[azapositionrow], tr.position-row');
  if (!rows.length) return;

  const holdings = [];

  rows.forEach((row) => {
    // 1. Hitta länken med bolags-/fondnamnet (ignorerar Köp/Sälj/Byt och kontonummer)
    const links = Array.from(row.querySelectorAll("a"));
    const assetLink = links.find(a => {
      const t = a.innerText.trim();
      return t && !["köp", "sälj", "byt"].includes(t.toLowerCase()) && !/^\d+$/.test(t);
    });

    if (!assetLink) return;
    const name = assetLink.innerText.trim();

    // 2. Hitta alla belopp med "kr" i radens celler (ignorerar + och - för daglig/total utveckling)
    const cells = Array.from(row.querySelectorAll("td"));
    let valueSek = 0;

    for (let i = cells.length - 1; i >= 0; i--) {
      const raw = cells[i].innerText.trim();
      if (!raw.includes("kr") || raw.includes("+") || raw.includes("-")) continue;

      const numMatch = raw.match(/[\d\s\u00A0]+(?:,\d+)?/);
      if (numMatch) {
        const cleaned = numMatch[0].replace(/[\s\u00A0]+/g, "").replace(",", ".");
        const num = Number(cleaned);
        if (!isNaN(num) && num > 0) {
          valueSek = num;
          break; // Första träffen bakifrån är kolumnen "Värde"
        }
      }
    }

    if (name && valueSek > 0) {
      const isFund = (assetLink.href && assetLink.href.includes("/fonder/")) ||
                     name.toLowerCase().includes("index") ||
                     name.toLowerCase().includes("fond") ||
                     name.toLowerCase().includes("zero") ||
                     name.toLowerCase().includes("spiltan");

      holdings.push({
        ticker: isFund ? name : guessTicker(name),
        name: name,
        value_sek: valueSek,
        is_fund: isFund
      });
    }
  });

  if (holdings.length > 0) {
    chrome.storage.local.set({ savedPortfolio: holdings, updatedAt: new Date().toLocaleTimeString() }, () => {
      console.log(`✅ Sparade ${holdings.length} innehav med exakta SEK-värden:`, holdings);
    });
  }
}

setTimeout(scrapeAndSavePortfolio, 1500);


function getStockTitle() {
  const headings = Array.from(document.querySelectorAll("h1, h2"));
  for (const el of headings) {
    const text = el.innerText.trim();
    if (
      text &&
      !text.toLowerCase().startsWith("köp") &&
      !text.toLowerCase().startsWith("sälj") &&
      !text.toLowerCase().includes("order")
    ) {
      return text;
    }
  }
  if (document.title) {
    return document.title.split("-")[0].trim();
  }
  return "Okänt värdepapper";
}

function renderBox(anchorElement, data) {
  let box = document.getElementById("avanza-copilot-box");
  if (!box) {
    box = document.createElement("div");
    box.id = "avanza-copilot-box";
    const container = anchorElement.closest("form") || anchorElement.parentElement?.parentElement?.parentElement || anchorElement.parentElement;
    if (container && container.parentNode) {
      container.parentNode.insertBefore(box, container);
    }
  }

  const borderColors = { green: "#10b981", yellow: "#f59e0b", red: "#ef4444" };
  box.style.borderLeftColor = borderColors[data.status] || "#f59e0b";

  const listItems = data.insights.map(item => `<li>${item}</li>`).join("");
  box.innerHTML = `
    <div class="copilot-header">
      <span>${data.headline}</span>
    </div>
    <ul>${listItems}</ul>
  `;
}

async function runAnalysis(anchorElement, stockName, amountSek) {
  const ticker = guessTicker(stockName);
  renderBox(anchorElement, {
    status: "yellow",
    headline: `⏳ Analyserar ${stockName} (${ticker})...`,
    insights: ["Hämtar marknadsdata från Yahoo Finance och räknar på din portfölj..."]
  });

  chrome.storage.local.get(["savedPortfolio"], async (res) => {
    const portfolio = res.savedPortfolio || [];

    if (portfolio.length === 0) {
      renderBox(anchorElement, {
        status: "yellow",
        headline: "⚠️ Ingen portfölj sparad ännu",
        insights: ["Gå till Min ekonomi → Innehav på Avanza en gång så läser tillägget automatiskt in dina aktier och fonder."]
      });
      return;
    }

    try {
      const response = await fetch("http://127.0.0.1:8000/analyze-trade", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          portfolio: portfolio,
          target_ticker: ticker,
          target_name: stockName,
          buy_amount_sek: Number(amountSek)
        })
      });

      const result = await response.json();
      renderBox(anchorElement, result);
    } catch (err) {
      renderBox(anchorElement, {
        status: "red",
        headline: "⚠️ Kunde inte nå Python-backenden",
        insights: ["Kontrollera att uvicorn körs på http://127.0.0.1:8000"]
      });
    }
  });
}

const observer = new MutationObserver(() => {
  scrapeAndSavePortfolio();

  const amountInput = document.querySelector('#inputAmount, input[data-e2e="inputAmount"]');
  if (amountInput && !amountInput.dataset.copilotExactBound) {
    amountInput.dataset.copilotExactBound = "true";

    amountInput.addEventListener("input", (e) => {
      clearTimeout(debounceTimer);
      const rawVal = e.target.value.replace(/[\s\u00A0]+/g, "").replace(",", ".");

      debounceTimer = setTimeout(() => {
        const numVal = Number(rawVal);
        if (rawVal && !isNaN(numVal) && numVal > 0) {
          runAnalysis(amountInput, getStockTitle(), numVal);
        }
      }, 400);
    });
  }
});

observer.observe(document.body, { childList: true, subtree: true });
