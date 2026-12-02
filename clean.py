"""Step 1: clean the three raw files, normalise names, save tidy CSVs + a data-quality log."""
import re, difflib
from collections import Counter
from pathlib import Path
import pandas as pd

RAW, OUT = Path("data_raw"), Path("data_clean")
OUT.mkdir(exist_ok=True)
SUFFIX = {"ltd", "limited", "inc", "llc", "co", "company", "corp"}
log = []

def note(source, row_id, issue, action):
    log.append({"source": source, "record": row_id, "issue": issue, "action": action})

def norm_key(name): ccn nsd  nsdn nsd
    s = re.sub(r"[^a-z0-9 ]", " ", str(name).lower().replace("&", " and "))
    return " ".join(w for w in s.split() if w not in SUFFIX)

def pretty(raw):
    s = str(raw).strip(" .,")
    return s.title() if s.islower() or s.isupper() else s

def canonical_map(names):
    """raw name -> one clean display name (typos/suffix/case differences merged)."""
    groups = []  # each: {"key", "raws": Counter}
    for raw in names:
        k = norm_key(raw)
        hit = next((g for g in groups if difflib.SequenceMatcher(None, g["key"], k).ratio() >= 0.85), None)
        if hit is None:
            hit = {"key": k, "raws": Counter()}
            groups.append(hit)
        hit["raws"][pretty(raw)] += 1
    return {raw: g["raws"].most_common(1)[0][0] for g in groups for raw in names
            if difflib.SequenceMatcher(None, g["key"], norm_key(raw)).ratio() >= 0.85}

def clean_docs(df, id_col, party_col, issue_col, kind, source, cmap):
    df = df.rename(columns={id_col: "doc_id", party_col: "party", issue_col: "issue_date"})
    keep, seen_id, seen_sig = [], set(), {}
    for _, r in df.iterrows():
        rid = r["doc_id"]
        if rid in seen_id:
            note(source, rid, "duplicate ID (exact repeat row)", "removed"); continue
        seen_id.add(rid)
        issue = pd.to_datetime(r["issue_date"], errors="coerce")
        if pd.isna(issue):
            note(source, rid, "missing/invalid issue date", "row removed"); continue
        amt = pd.to_numeric(r["amount"], errors="coerce")
        if pd.isna(amt) or amt <= 0:
            note(source, rid, f"missing or invalid amount ({r['amount']})", "row removed"); continue
        due = pd.to_datetime(r["due_date"], errors="coerce")
        if pd.isna(due):
            due = issue + pd.Timedelta(days=30)
            note(source, rid, "missing due date", "set to issue date + 30 days")
        party = cmap[r["party"]]
        if str(r["party"]).strip() != party:
            note(source, rid, f"name '{r['party']}' differs from standard", f"standardised to '{party}'")
        sig = (party, issue, amt)
        if sig in seen_sig:
            note(source, rid, f"same party/date/amount as {seen_sig[sig]} (likely duplicate)", "removed"); continue
        seen_sig[sig] = rid
        keep.append({"doc_id": rid, "kind": kind, "party": party, "issue_date": issue.date().isoformat(),
                     "due_date": due.date().isoformat(), "amount": round(float(amt), 2)})
    return pd.DataFrame(keep)

inv = pd.read_csv(RAW / "sales_invoices.csv")
bills = pd.read_csv(RAW / "supplier_bills.csv")
txn = pd.read_csv(RAW / "cash_transactions.csv")

ar_names = list(inv["customer"]) + list(txn.loc[txn["type"] == "receipt", "party"])
ap_names = list(bills["vendor"]) + list(txn.loc[txn["type"] == "payment", "party"])
ex_names = list(txn.loc[txn["type"] == "expense", "party"])
cmap_ar, cmap_ap, cmap_ex = canonical_map(ar_names), canonical_map(ap_names), canonical_map(ex_names)

docs = pd.concat([
    clean_docs(inv, "invoice_id", "customer", "invoice_date", "AR", "sales_invoices", cmap_ar),
    clean_docs(bills, "bill_id", "vendor", "bill_date", "AP", "supplier_bills", cmap_ap)], ignore_index=True)

doc_party = dict(zip(docs.doc_id, docs.party))
rows, seen = [], set()
for _, r in txn.iterrows():
    tid = r["txn_id"]
    if tid in seen:
        note("cash_transactions", tid, "duplicate transaction ID", "removed"); continue
    seen.add(tid)
    d = pd.to_datetime(r["date"], errors="coerce")
    if pd.isna(d):
        note("cash_transactions", tid, f"invalid date ({r['date']})", "row removed"); continue
    amt = pd.to_numeric(r["amount"], errors="coerce")
    if pd.isna(amt) or amt <= 0:
        note("cash_transactions", tid, "missing or invalid amount", "row removed"); continue
    if r["type"] not in {"receipt", "payment", "expense"}:
        note("cash_transactions", tid, f"unknown type {r['type']}", "row removed"); continue
    ref = r["ref_id"] if isinstance(r["ref_id"], str) and r["ref_id"] else ""
    cmap = {"receipt": cmap_ar, "payment": cmap_ap, "expense": cmap_ex}[r["type"]]
    party, flag = cmap.get(r["party"], pretty(r["party"])), ""
    if ref and ref in doc_party:
        party = doc_party[ref]
    elif ref:
        flag = "orphan: no matching invoice/bill"
        note("cash_transactions", tid, f"references {ref}, which does not exist", "kept, flagged as orphan")
    rows.append({"txn_id": tid, "date": d.date().isoformat(), "type": r["type"], "party": party,
                 "ref_id": ref, "amount": round(float(amt), 2), "note": flag})
txns = pd.DataFrame(rows)

# receipts that exceed their invoice are worth a human look
paid = txns[txns.ref_id != ""].groupby("ref_id").amount.sum()
for _, d in docs.iterrows():
    if paid.get(d.doc_id, 0) > d.amount + 0.005:
        note("combined", d.doc_id, "paid more than invoiced", "flagged")

docs.to_csv(OUT / "documents.csv", index=False)
txns.to_csv(OUT / "transactions.csv", index=False)
pd.DataFrame(log).to_csv(OUT / "data_quality_log.csv", index=False)
print(f"documents: {len(docs)}  transactions: {len(txns)}  issues logged: {len(log)}")
