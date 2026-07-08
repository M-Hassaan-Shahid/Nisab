/* Nisab UI — guided wizard, live rates, breakdown, PDF export. */

const $ = (id) => document.getElementById(id);

const STEPS = [
  {
    key: "cash",
    title: "Cash & savings",
    help: "Everything in bank accounts, mobile wallets, and cash at home — yours as of today.",
    fields: [{ id: "cash", label: "Total cash & bank balances" }],
  },
  {
    key: "gold",
    title: "Gold",
    help: "Jewellery, coins, bars — by weight and karat. We convert to pure-gold content.",
    gold: true,
  },
  {
    key: "silver",
    title: "Silver",
    help: "Silver jewellery, coins, or bars, in grams.",
    fields: [{ id: "silver_grams", label: "Silver weight (grams)" }],
  },
  {
    key: "business",
    title: "Business & investments",
    help: "Stock you hold for sale (at what it would sell for today) and shares or funds held for trading.",
    fields: [
      { id: "business_inventory", label: "Business inventory value" },
      { id: "investments", label: "Investments & shares value" },
    ],
  },
  {
    key: "receivables",
    title: "Money owed to you",
    help: "Loans you made and payments you're confident of receiving.",
    fields: [{ id: "receivables", label: "Expected receivables" }],
  },
  {
    key: "liabilities",
    title: "Debts you owe",
    help: "Debts and bills due within the coming year — these are deducted.",
    fields: [{ id: "liabilities", label: "Debts due within the year" }],
  },
];

const state = {
  step: 0,
  values: {},
  goldEntries: [{ grams: "", karat: 22 }],
};

/* ---- rates ---- */
async function loadRates() {
  const currency = $("currency").value;
  const status = $("rateStatus");
  try {
    const resp = await fetch(`/api/rates?currency=${currency}`);
    if (!resp.ok) throw new Error();
    const r = await resp.json();
    $("goldRate").value = r.gold_per_gram.toFixed(2);
    $("silverRate").value = r.silver_per_gram.toFixed(2);
    status.textContent = `Live rates loaded (${r.source === "cache" ? "today's cached" : "just fetched"}) — adjust if your local market differs.`;
    status.className = "rate-status live";
  } catch {
    status.textContent = "Live rates unavailable — enter your local per-gram rates below.";
    status.className = "rate-status";
  }
}
$("currency").addEventListener("change", loadRates);
loadRates();

/* ---- wizard ---- */
$("startBtn").addEventListener("click", () => {
  if (!(+$("goldRate").value > 0) || !(+$("silverRate").value > 0)) {
    $("rateStatus").textContent = "Enter gold and silver rates first — they set your nisab threshold.";
    $("rateStatus").className = "rate-status";
    return;
  }
  $("intro").hidden = true;
  $("wizard").hidden = false;
  state.step = 0;
  renderStep();
});

function renderStep() {
  const step = STEPS[state.step];
  $("stepCount").textContent = `Step ${state.step + 1} of ${STEPS.length}`;
  $("progressFill").style.width = `${(state.step / STEPS.length) * 100}%`;
  $("stepTitle").textContent = step.title;
  $("stepHelp").textContent = step.help;
  $("backBtn").style.visibility = state.step === 0 ? "hidden" : "visible";
  $("nextBtn").textContent = state.step === STEPS.length - 1 ? "Calculate" : "Next";

  const wrap = $("stepFields");
  wrap.innerHTML = "";
  if (step.gold) {
    state.goldEntries.forEach((entry, i) => {
      const row = document.createElement("div");
      row.className = "gold-row";
      row.innerHTML = `
        <label>Weight (grams)
          <input type="number" min="0" step="any" value="${entry.grams}" data-i="${i}" data-k="grams" inputmode="decimal">
        </label>
        <select data-i="${i}" data-k="karat">
          ${[24, 22, 21, 18, 14, 10].map((k) => `<option value="${k}" ${k === +entry.karat ? "selected" : ""}>${k}k</option>`).join("")}
        </select>`;
      wrap.appendChild(row);
    });
    const add = document.createElement("button");
    add.className = "add-row";
    add.textContent = "+ add another gold item";
    add.addEventListener("click", () => {
      saveGoldInputs();
      state.goldEntries.push({ grams: "", karat: 22 });
      renderStep();
    });
    wrap.appendChild(add);
  } else {
    step.fields.forEach((f) => {
      const label = document.createElement("label");
      label.innerHTML = `${f.label}
        <input type="number" min="0" step="any" id="f_${f.id}"
          value="${state.values[f.id] ?? ""}" inputmode="decimal" placeholder="0">`;
      wrap.appendChild(label);
    });
  }
}

function saveGoldInputs() {
  document.querySelectorAll("#stepFields [data-i]").forEach((el) => {
    state.goldEntries[+el.dataset.i][el.dataset.k] = el.value;
  });
}

function saveStep() {
  const step = STEPS[state.step];
  if (step.gold) {
    saveGoldInputs();
  } else {
    step.fields.forEach((f) => {
      state.values[f.id] = +($(`f_${f.id}`).value || 0);
    });
  }
}

$("backBtn").addEventListener("click", () => {
  saveStep();
  if (state.step > 0) {
    state.step -= 1;
    renderStep();
  }
});

$("nextBtn").addEventListener("click", async () => {
  saveStep();
  if (state.step < STEPS.length - 1) {
    state.step += 1;
    renderStep();
    return;
  }
  await calculate();
});

/* ---- calculate & results ---- */
function payload() {
  return {
    cash: state.values.cash || 0,
    gold: state.goldEntries
      .filter((e) => +e.grams > 0)
      .map((e) => ({ grams: +e.grams, karat: +e.karat })),
    silver_grams: state.values.silver_grams || 0,
    business_inventory: state.values.business_inventory || 0,
    investments: state.values.investments || 0,
    receivables: state.values.receivables || 0,
    liabilities: state.values.liabilities || 0,
    gold_rate_per_gram: +$("goldRate").value,
    silver_rate_per_gram: +$("silverRate").value,
    nisab_standard: "silver",
    currency: $("currency").value,
  };
}

const fmt = (v) =>
  `${$("currency").value} ${(+v).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;

async function calculate() {
  const resp = await fetch("/api/calculate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload()),
  });
  const body = await resp.json();
  if (!resp.ok) {
    $("stepHelp").textContent = body.detail || "Something went wrong — check your inputs.";
    return;
  }

  $("wizard").hidden = true;
  $("results").hidden = false;

  if (body.meets_nisab) {
    $("verdictTitle").textContent = "Your Zakat this year";
    $("verdictAmount").textContent = fmt(body.zakat_due);
  } else {
    $("verdictTitle").textContent = "Below nisab";
    $("verdictAmount").textContent = "No Zakat due";
  }

  const bd = $("breakdown");
  bd.innerHTML = "";
  const row = (label, value, cls = "", detail = "") => {
    const div = document.createElement("div");
    div.className = `row ${cls}`;
    div.innerHTML = `<span>${label}${detail ? `<span class="detail">${detail}</span>` : ""}</span><span>${value}</span>`;
    bd.appendChild(div);
  };
  body.line_items.forEach((li) => row(li.label, fmt(li.amount), "", li.detail));
  if (body.liabilities) row("Less: debts due", `− ${fmt(body.liabilities)}`, "neg");
  row("Net zakatable wealth", fmt(body.net_wealth), "total");
  row(
    `Nisab threshold (${body.nisab_standard})`,
    fmt(body.nisab_threshold),
    "",
    body.meets_nisab ? "your wealth meets or exceeds this" : "your wealth is below this"
  );
  if (body.meets_nisab) row("Zakat due (2.5%)", fmt(body.zakat_due), "total");
}

$("pdfBtn").addEventListener("click", async () => {
  const resp = await fetch("/api/pdf", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload()),
  });
  const blob = await resp.blob();
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = "zakat-calculation.pdf";
  a.click();
  URL.revokeObjectURL(a.href);
});

$("restartBtn").addEventListener("click", () => location.reload());
