const TABS = {IN:"Indian stocks", US:"US stocks", gold:"Gold", plan:"My plan", fixed:"FD & bonds", news:"News & record"};
let D = null, tab = "IN", openSet = new Set(), alerts = [];
const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const store = {get(k, d){try{return JSON.parse(localStorage.getItem(k)) ?? d}catch{return d}}, set(k, v){try{localStorage.setItem(k, JSON.stringify(v))}catch{}}};
const n = (x, d=1) => x == null ? "–" : x.toLocaleString("en-IN", {maximumFractionDigits:d});
const pct = x => x == null ? "–" : n(x*100) + "%";
const money = (x, m) => (m === "IN" ? "₹" : "$") + n(x, 2);
const link = (url, text) => /^https?:\/\//.test(url) ? `<a href="${esc(url)}" target="_blank" rel="noopener">${esc(text)}</a>` : esc(text);
const news = list => list.length ? "<ul>" + list.map(x => `<li>${link(x.link, x.title)} <span class="mut">${esc(x.date)}</span></li>`).join("") + "</ul>" : `<p class="mut">No headlines.</p>`;
const table = (head, rows) => `<div class="scroll"><table><tr>${head.map(h=>`<th>${h}</th>`).join("")}</tr>${rows.map(r=>`<tr>${r.map(c=>`<td>${c}</td>`).join("")}</tr>`).join("")}</table></div>`;

function stockView(m) {
  const list = D.stocks.filter(s => s.market === m && s.top);
  const total = D.stocks.filter(s => s.market === m).length;
  return `<h2>Top ${list.length} of ${total} tracked, by model score</h2>` + list.map(s => {
    const f = s.fund, ranked = Object.entries(s.factors).filter(e => e[1] != null).sort((a,b) => a[1]-b[1]);
    const weak = ranked.slice(0,2).map(e => e[0]), strong = ranked.slice(-2).map(e => e[0]);
    return `<details data-s="${esc(s.symbol)}" ${openSet.has(s.symbol)?"open":""}><summary><div class="score">${n(s.score,0)}</div>
    <div><b>${esc(s.name)}</b><div class="mut">${esc(s.sector)} · data coverage ${s.coverage}%</div></div>
    <div class="r">${money(s.price,m)}<div class="${s.day_pct<0?"bad":"good"}">${n(s.day_pct,2)}%</div></div></summary>
    <p><b>Why:</b> strongest on ${esc(strong.join(" and "))}; weakest on ${esc(weak.join(" and "))}.</p>
    ${Object.entries(s.factors).map(([k,v]) => `<div class="bar">${k} <span><i style="width:${v??0}%"></i></span> ${n(v,0)}</div>`).join("")}
    ${table(["Parameter","Value"], [["P/E trailing",n(f.trailingPE)],["P/E forward",n(f.forwardPE)],["Revenue growth",pct(f.revenueGrowth)],["Earnings growth",pct(f.earningsGrowth)],["Return on equity",pct(f.returnOnEquity)],["Debt / equity (%)",n(f.debtToEquity)],["6-month return",pct(s.r6)],["12-month return",pct(s.r12)],["Yearly volatility",pct(s.vol)]])}
    ${s.note?`<p><b>Research note (28 Nov 2026):</b> ${esc(s.note)}</p>`:""}${s.risk?`<p><b>Key risk:</b> ${esc(s.risk)}</p>`:""}
    <p><b>What would change this view:</b> a drop in ${esc(strong.join(" or "))} scores at the next results.</p>${news(s.news)}
    <p class="mut">Price date ${esc(s.price_date)} · fetched ${esc(new Date(s.fetched).toLocaleString())} · ${link("https://finance.yahoo.com/quote/"+encodeURIComponent(s.symbol),"Source: Yahoo Finance")}</p></details>`;
  }).join("");
}
function goldView() {
  const g = D.gold; if (!g) return `<p class="card">Gold data unavailable.</p>`;
  const local = store.get("mcx", "");
  const rows = (r, m) => table(["Months ahead","Low","Base","High"], r.map(x => [x.month, money(Math.round(x.low),m), money(Math.round(x.base),m), money(Math.round(x.high),m)]));
  return `<div class="grid"><div class="card">US (COMEX futures)<div class="score">${money(g.usd,"US")}</div><span class="mut">per troy ounce</span></div>
  <div class="card">India, estimated<div class="score">${money(Math.round(g.inr),"IN")}</div><span class="mut">per 10 g, 24K</span></div></div>
  <p class="mut">Estimate = US price × USD/INR ${n(g.usdinr,2)} ÷ 31.1035 × 10, plus ${g.import_duty_pct}% import duty and ${g.gst_pct}% GST. It is not an MCX or jeweller quote.</p>
  <div class="card"><label>Today's MCX or jeweller price per 10 g (optional, you enter it)<input id="mcx" type="number" value="${esc(local)}"></label><div id="prem"></div></div>
  <h2>Next 6 months: India (₹ per 10 g)</h2>${rows(g.inr_range,"IN")}<h2>Next 6 months: US ($ per ounce)</h2>${rows(g.usd_range,"US")}
  <p class="mut">Ranges come from the past year's volatility. Base is today's price (no direction assumed). The price has roughly an 80% chance of ending inside the range only if volatility behaves as before; news and duty changes can break it.</p>`;
}
function premium() {
  const v = +$("mcx").value; store.set("mcx", $("mcx").value);
  $("prem").textContent = v > 0 ? `Difference from estimate: ${n((v/D.gold.inr-1)*100,2)}%` : "";
}
// Starting rules of thumb; percentages of the total: Indian stocks, US stocks, bonds, gold, FD
const MIX = {low:[20,5,35,10,30], medium:[40,15,20,10,15], high:[55,20,10,10,5]};
function planView() {
  const p = store.get("plan", {amount:100000, years:5, risk:"medium", goal:""});
  return `<div class="card grid"><label>Goal<input id="goal" value="${esc(p.goal)}"></label><label>Amount (₹)<input id="amount" type="number" min="0" value="${esc(p.amount)}"></label>
  <label>Years<input id="years" type="number" min="0" value="${esc(p.years)}"></label><label>Risk level<select id="risk">${["low","medium","high"].map(r=>`<option ${r===p.risk?"selected":""}>${r}</option>`).join("")}</select></label></div><div id="mix"></div>`;
}
function mix() {
  const p = {goal:$("goal").value, amount:+$("amount").value, years:+$("years").value, risk:$("risk").value}; store.set("plan", p);
  let m = [...MIX[p.risk]];
  if (p.years < 3) m = [0,0,40,5,55]; else if (p.years < 5) { const a=m[0]/2, b=m[1]/2; m=[m[0]-a,m[1]-b,m[2]+a,m[3],m[4]+b]; }
  const names = ["Indian stocks","US stocks","Bonds","Gold","FD"];
  const cap = p.amount * 0.05;
  $("mix").innerHTML = table(["Instrument","Share","Amount"], names.map((x,i)=>[x, n(m[i])+"%", money(Math.round(p.amount*m[i]/100),"IN")])) +
  `<p>Limits: at most <b>${money(Math.round(cap),"IN")}</b> (5%) in any one stock and no more than 25% of your stock money in one sector.</p>
  <p class="mut">These splits are simple starting rules, not tailored advice. Keep an emergency fund outside them. For US stocks, check remittance rules, bank and FX fees, and tax on gains and dividends first.</p>`;
}
function fixedView() {
  const rows = store.get("fixed", [["Bank FD","","","No rating","",""],["Government bond","","","Sovereign","",""],["Corporate bond","","","","",""]]);
  return `<div class="card"><label>Your tax slab incl. cess (%)<input id="slab" type="number" value="${esc(store.get("slab",31.2))}"></label></div>
  <p class="mut">Enter current quotes. Post-tax assumes interest taxed at your slab; capital gains and tax-free bonds differ.</p>` +
  rows.map((r,i)=>`<div class="card grid fx">${["Name","Yearly rate %","Lock-in (years)","Credit rating","Liquidity / exit penalty"].map((h,j)=>`<label>${h}<input data-i="${i}" data-j="${j}" value="${esc(r[j])}"></label>`).join("")}<div>Post-tax return<div class="score" id="pt${i}">–</div></div></div>`).join("");
}
function fixedCalc() {
  const rows = [0,1,2].map(i => [...document.querySelectorAll(`input[data-i="${i}"]`)].map(e=>e.value));
  const slab = +$("slab").value; store.set("fixed", rows); store.set("slab", slab);
  rows.forEach((r,i) => $("pt"+i).textContent = r[1] ? n(r[1]*(1-slab/100),2)+"%" : "–");
}
function newsView() {
  const r = D.record, bt = ["IN","US"].map(m => { const b = D.backtest[m]; return b ? [m, b.months, n(b.strategy_pct)+"%", n(b.benchmark_pct)+"%", n(b.months_beating_pct,0)+"%"] : [m,"–","–","–","–"]; });
  return `<h2>Macro view</h2><p class="card">${esc(D.macro_note)}</p><h2>India</h2>${news(D.macro_news.IN)}<h2>US</h2>${news(D.macro_news.US)}
  <h2>Track record of logged picks (after 30 days)</h2><p class="card">${r.logged} logged, ${r.matured} old enough. ${r.matured?`${n(r.beat_pct,0)}% beat their index; average difference ${n(r.avg_excess_pct,2)}%.`:"No results yet."}</p>
  <h2>Backtest: momentum only, top 5 monthly</h2>${table(["Market","Months","Picks","Index","Months ahead of index"], bt)}
  <p class="mut">This does not test the full score. It uses today's stock list (which flatters results), 0.2% monthly cost, no tax, and compares dividend-adjusted stocks with price-only indices.</p>
  ${D.errors.length?`<h2>Data problems</h2><ul class="mut">${D.errors.map(e=>`<li>${esc(e)}</li>`).join("")}</ul>`:""}`;
}
function render() {
  $("nav").innerHTML = Object.entries(TABS).map(([k,v])=>`<button data-t="${k}" class="${k===tab?"on":""}">${v}</button>`).join("") + `<button id="notify">Enable alerts</button>`;
  $("alerts").innerHTML = (D?.demo?`<div class="warn"><b>DEMO MODE: every price, score and headline here is made up.</b></div>`:"") + alerts.slice(-5).map(a=>`<div class="warn">${esc(a)}</div>`).join("");
  if (!D || !D.stocks.length) { $("view").innerHTML = ""; return; }
  $("view").innerHTML = ({IN:()=>stockView("IN"), US:()=>stockView("US"), gold:goldView, plan:planView, fixed:fixedView, news:newsView})[tab]();
  if (tab==="gold" && D.gold) premium(); if (tab==="plan") mix(); if (tab==="fixed") fixedCalc();
}
function checkAlerts() {
  const old = store.get("last"+(D.demo?"demo":""), null), now = {}, fresh = [];
  D.stocks.forEach(s => { now[s.symbol] = {score:s.score, top:s.top, day:s.price_date, moved:Math.abs(s.day_pct)>=4};
    const o = old?.[s.symbol]; if (!o) return;
    if (s.top !== o.top) fresh.push(`${s.name} ${s.top?"entered":"left"} the top list`);
    else if (Math.abs(s.score-o.score) >= 8) fresh.push(`${s.name} score ${o.score} → ${s.score}`);
    if (now[s.symbol].moved && !(o.moved && o.day===s.price_date)) fresh.push(`${s.name} moved ${n(s.day_pct)}% in a day`); });
  store.set("last"+(D.demo?"demo":""), now); alerts.push(...fresh);
  if (fresh.length && window.Notification?.permission === "granted") navigator.serviceWorker?.ready.then(r => r.showNotification("Invest Desk", {body:fresh.slice(0,4).join("\n"), icon:"icon-192.png"})).catch(()=>{})
}
async function load() {
  try {
    const next = await (await fetch("data.json?t=" + Date.now(), {cache:"no-store"})).json(), changed = next.updated !== D?.updated;
    D = next;
    $("stamp").textContent = D.updated ? `Updated ${new Date(D.updated).toLocaleString()}${D.status==="ok"?"":" · "+D.status}` : D.status;
    // keep typed values: only redraw when data changed and no field is being edited
    if (changed && D.stocks.length) checkAlerts();
    if (changed && !["INPUT","SELECT"].includes(document.activeElement?.tagName)) render();
  } catch { $("stamp").textContent = "Cannot load new data. Check your connection."; }
  setTimeout(load, D?.updated ? 60000 : 5000);
}
document.addEventListener("click", e => {
  if (e.target.dataset.t) { tab = e.target.dataset.t; render(); }
  if (e.target.id === "notify") window.Notification ? Notification.requestPermission().then(p => alert("Alerts: "+p)) : alert("This browser does not support alerts.");
});
document.addEventListener("toggle", e => { const s = e.target.dataset?.s; if (s) e.target.open ? openSet.add(s) : openSet.delete(s); }, true);
document.addEventListener("input", () => { if (tab==="gold") premium(); if (tab==="plan") mix(); if (tab==="fixed") fixedCalc(); });
if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(()=>{});
render(); load();
