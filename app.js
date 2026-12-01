const $ = s => document.querySelector(s), dlg = $("#dlg");
const money = n => (n < 0 ? "-" : "") + "$" + Math.abs(n).toLocaleString(undefined, {minimumFractionDigits: 2, maximumFractionDigits: 2});
const esc = s => String(s ?? "").replace(/[&<>"]/g, c => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
const nice = d => new Date(d + "T00:00").toLocaleDateString(undefined, {day: "numeric", month: "short", year: "numeric"});
async function api(url, method = "GET", body) {
  const r = await fetch(url, {method, headers: {"Content-Type": "application/json"}, body: body && JSON.stringify(body)});
  const j = await r.json(); if (!r.ok) throw new Error(j.error || "Something went wrong"); return j;
}
const table = (cols, rows, empty = "Nothing here - nice.") => !rows.length ? `<p class="empty">${empty}</p>` :
  `<table><thead><tr>${cols.map(c => `<th class="${c.n ? "n" : ""}">${c.h}</th>`).join("")}</tr></thead><tbody>${
   rows.map(r => `<tr>${cols.map(c => `<td class="${c.n ? "n" : ""}">${c.f(r)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
const pill = s => `<span class="pill ${s}">${{overdue: "Overdue", paid: "Paid", open: "Open"}[s]}</span>`;

document.querySelectorAll(".tab").forEach(b => b.onclick = () => {
  document.querySelectorAll(".tab,section").forEach(e => e.classList.remove("on"));
  b.classList.add("on"); $("#" + b.dataset.t).classList.add("on");
});

function drawChart(m) {
  const W = 760, H = 340, L = 60, B = 60, T = 44, max = Math.max(...m.flatMap(x => [x.in, x.out])) * 1.15 || 1;
  const bw = (W - L - 20) / m.length, y = v => T + (H - T - B) * (1 - v / max);
  let s = `<text x="${L}" y="20" font-size="14" font-weight="600">Cash received vs cash paid out, per month</text>
   <rect x="${W-230}" y="8" width="12" height="12" fill="#111"/><text x="${W-213}" y="19" font-size="12">Money in</text>
   <rect x="${W-140}" y="8" width="12" height="12" fill="#fff" stroke="#111" stroke-width="1.5"/><text x="${W-123}" y="19" font-size="12">Money out</text>`;
  for (let i = 0; i <= 4; i++) { const v = max * i / 4;
    s += `<line x1="${L}" x2="${W-10}" y1="${y(v)}" y2="${y(v)}" stroke="#e6e6e6"/><text x="${L-8}" y="${y(v)+4}" font-size="11" text-anchor="end">$${Math.round(v).toLocaleString()}</text>`; }
  m.forEach((x, i) => { const cx = L + i * bw + bw / 2, w = bw * .28;
    s += `<rect x="${cx-w-2}" y="${y(x.in)}" width="${w}" height="${H-B-y(x.in)}" fill="#111"/>
     <rect x="${cx+2}" y="${y(x.out)}" width="${w}" height="${H-B-y(x.out)}" fill="#fff" stroke="#111" stroke-width="1.5"/>
     <text x="${cx-w/2-2}" y="${y(x.in)-4}" font-size="10" text-anchor="middle">${x.in ? Math.round(x.in) : ""}</text>
     <text x="${cx+w/2+2}" y="${y(x.out)-4}" font-size="10" text-anchor="middle">${Math.round(x.out)}</text>
     <text x="${cx}" y="${H-B+18}" font-size="12" text-anchor="middle">${new Date(x.month+"-01T00:00").toLocaleDateString(undefined,{month:"short"})}</text>
     <text x="${cx}" y="${H-B+34}" font-size="11" text-anchor="middle" font-weight="600">${x.net>=0?"+":"-"}$${Math.abs(Math.round(x.net)).toLocaleString()}</text>`; });
  s += `<text x="${L-8}" y="${H-B+34}" font-size="11" text-anchor="end">Net</text><line x1="${L}" x2="${W-10}" y1="${H-B}" y2="${H-B}" stroke="#111"/>`;
  $("#chart").innerHTML = s;
}

async function loadOverview() {
  const s = await api("/api/summary"), k = s.kpis;
  $("#sub").textContent = `Figures as of ${nice(s.as_of)} · assumes $${k.opening_balance.toLocaleString()} in the bank on 1 June`;
  $("#hello").innerHTML = `Here's the honest picture: you have <b>${money(k.cash_on_hand)}</b> in the bank. Customers still owe you <b>${money(k.ar_outstanding)}</b>, and <b>${money(k.ar_overdue)}</b> of that is already late. You owe suppliers <b>${money(k.ap_outstanding)}</b>${k.ap_overdue ? `, with ${money(k.ap_overdue)} past due` : ""}. If everyone paid up today and you cleared your bills, you'd have <b>${money(k.after_collecting_and_paying)}</b>.`;
  const c = (t, v, sub, d) => `<div class="card ${d ? "dark" : ""}"><small>${t}</small><b>${v}</b><span>${sub}</span></div>`;
  $("#cards").innerHTML = c("Cash on hand", money(k.cash_on_hand), `${money(k.cash_in)} in, ${money(k.cash_out)} out`, 1) +
    c("Owed to you", money(k.ar_outstanding), `${k.ar_overdue_count} invoice(s) overdue`) +
    c("You owe", money(k.ap_outstanding), `${k.ap_overdue_count} bill(s) overdue`) +
    c("Overdue from customers", money(k.ar_overdue), "worth a polite nudge");
  drawChart(s.monthly);
  const late = r => [{h: "Who", f: r => esc(r.party)}, {h: "Reference", f: r => esc(r.doc_id)}, {h: "Due", f: r => nice(r.due_date)},
    {h: "Days late", n: 1, f: r => r.days_overdue}, {h: "Still owed", n: 1, f: r => money(r.outstanding)}];
  $("#lateAR").innerHTML = table(late(), s.overdue_ar, "No customer is behind. 🎉");
  $("#lateAP").innerHTML = table(late(), s.overdue_ap, "You're up to date with suppliers.");
  const ag = (t, a) => `<h3 style="font-size:.95rem;margin:14px 0 4px">${t}</h3>` + table([{h: "Bucket", f: r => r.bucket}, {h: "Items", n: 1, f: r => r.count}, {h: "Amount", n: 1, f: r => money(r.amount)}], a);
  $("#aging").innerHTML = ag("Customers (receivables)", s.aging_ar) + ag("Suppliers (payables)", s.aging_ap);
}

const docCols = () => [{h: "ID", f: r => `<b>${esc(r.doc_id)}</b>`}, {h: "Who", f: r => esc(r.party)}, {h: "Issued", f: r => nice(r.issue_date)}, {h: "Due", f: r => nice(r.due_date)},
  {h: "Amount", n: 1, f: r => money(r.amount)}, {h: "Paid", n: 1, f: r => money(r.paid)}, {h: "Left", n: 1, f: r => money(r.outstanding)}, {h: "Status", f: r => pill(r.status)},
  {h: "", f: r => `<button class="b ghost sm" onclick="loadAudit('${r.doc_id}')">Audit</button> <button class="b ghost sm" onclick='openForm("doc","${r.kind}",${JSON.stringify(r)})'>Edit</button> <button class="b sm" onclick="del('documents','${r.doc_id}')">Delete</button>`}];
async function loadDocs() {
  const d = await api("/api/documents");
  $("#arT").innerHTML = table(docCols(), d.filter(x => x.kind === "AR"));
  $("#apT").innerHTML = table(docCols(), d.filter(x => x.kind === "AP"));
}
async function loadTxns() {
  const t = await api("/api/transactions");
  $("#txnT").innerHTML = table([{h: "ID", f: r => esc(r.txn_id)}, {h: "Date", f: r => nice(r.date)}, {h: "Type", f: r => r.type}, {h: "Who", f: r => esc(r.party)},
    {h: "For", f: r => esc(r.ref_id) || "-"}, {h: "Amount", n: 1, f: r => (r.type === "receipt" ? "+" : "-") + money(r.amount).replace("-", "")},
    {h: "Note", f: r => esc(r.note)}, {h: "", f: r => `<button class="b ghost sm" onclick='openForm("txn",null,${JSON.stringify(r)})'>Edit</button> <button class="b sm" onclick="del('transactions','${r.txn_id}')">Delete</button>`}], t);
}
async function loadLog() {
  const l = await api("/api/quality-log");
  $("#logT").innerHTML = table([{h: "File", f: r => r.source}, {h: "Record", f: r => esc(r.record)}, {h: "What we found", f: r => esc(r.issue)}, {h: "What we did", f: r => esc(r.action)}], l);
}
async function loadAudit(id) {
  if (!id) return; $("#auditId").value = id;
  document.querySelector('[data-t="audit"]').click();
  try {
    const a = await api("/api/audit/" + encodeURIComponent(id)), d = a.document;
    $("#auditOut").innerHTML = `<p><b>${esc(d.doc_id)}</b> · ${esc(d.party)} · ${pill(d.status)}${d.days_overdue && d.status === "overdue" ? ` (${d.days_overdue} days late)` : ""}</p>
     <div class="timeline"><div><b>Issued ${nice(d.issue_date)}</b><br>${money(d.amount)} · due ${nice(d.due_date)}</div>
     ${a.payments.map(p => `<div><b>${nice(p.date)}</b> - ${d.kind === "AR" ? "received" : "paid"} ${money(p.amount)} <small>(${p.txn_id})</small><br><small>Balance after: ${money(p.balance_after)}</small></div>`).join("") || "<div><i>No payments yet.</i></div>"}
     <div><b>Today</b><br>${money(d.outstanding)} still ${d.kind === "AR" ? "owed to you" : "to pay"}</div></div>
     <h3 style="font-size:.95rem">Cleaning notes for this record</h3>${a.cleaning_notes.map(n => `<div class="note">${esc(n.issue)} → <b>${esc(n.action)}</b></div>`).join("") || '<p class="empty">Nothing needed fixing.</p>'}`;
  } catch (e) { $("#auditOut").innerHTML = `<p class="empty">${esc(e.message)}</p>`; }
}

let form = null;
const F = {doc: [["doc_id", "ID (e.g. INV-2001)"], ["party", "Customer / supplier name"], ["issue_date", "Issue date", "date"], ["due_date", "Due date", "date"], ["amount", "Amount", "number"]],
  txn: [["txn_id", "ID (e.g. T100)"], ["date", "Date", "date"], ["type", "Type", "select"], ["party", "Who"], ["ref_id", "Invoice / bill it pays (optional)"], ["amount", "Amount", "number"]]};
function openForm(kind, docKind, rec) {
  form = {kind, docKind, editing: !!rec}; $("#err").style.display = "none";
  $("#dTitle").textContent = (rec ? "Edit " : "New ") + (kind === "doc" ? (docKind === "AR" ? "invoice" : "bill") : "cash movement");
  $("#fields").innerHTML = F[kind].map(([k, l, t]) => `<label>${l}</label>` + (t === "select" ?
    `<select name="${k}"><option value="receipt">Receipt (money in)</option><option value="payment">Payment to supplier</option><option value="expense">Expense</option></select>` :
    `<input name="${k}" type="${t || "text"}" step="0.01" ${k.endsWith("_id") && k !== "ref_id" && rec ? "readonly" : ""} ${k === "ref_id" ? "" : "required"} value="${esc(rec?.[k] ?? "")}">`)).join("");
  if (rec && kind === "txn") $("[name=type]").value = rec.type;
  dlg.showModal();
}
$("#frm").onsubmit = async e => {
  e.preventDefault(); const data = Object.fromEntries(new FormData($("#frm")));
  if (form.kind === "doc") data.kind = form.docKind;
  const c = form.kind === "doc" ? "documents" : "transactions", id = data[form.kind === "doc" ? "doc_id" : "txn_id"];
  try { await api(`/api/${c}${form.editing ? "/" + encodeURIComponent(id) : ""}`, form.editing ? "PUT" : "POST", data); dlg.close(); refresh(); }
  catch (er) { $("#err").textContent = er.message; $("#err").style.display = "block"; }
};
async function del(c, id) { if (confirm(`Delete ${id}? This can't be undone.`)) { await api(`/api/${c}/${encodeURIComponent(id)}`, "DELETE"); refresh(); } }
const refresh = () => Promise.all([loadOverview(), loadDocs(), loadTxns(), loadLog()]);
refresh();
