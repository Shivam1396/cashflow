"""Step 2: Flask + MongoDB cash-flow app.  Run:  python app.py   then open http://localhost:5000"""
import difflib, os
import pandas as pd
from flask import Flask, jsonify, request, send_from_directory
from core import status_table, summary
from clean import norm_key, pretty  # noqa: re-uses the same name rules (also re-runs cleaning, harmless)

AS_OF = os.environ.get("AS_OF", "2026-12-01")   # "today" for the demo data
OPENING = float(os.environ.get("OPENING_BALANCE", 10000))  # assumed cash in bank on 1 June 2026
ncjsvbsdvjsdbvj
def connect():
    uri = os.environ.get("MONGO_URI", "mongodb://localhost:27017")
    try:
        from pymongo import MongoClient
        c = MongoClient(uri, serverSelectionTimeoutMS=1500); c.admin.command("ping")
        print("Connected to MongoDB at", uri); return c["cashflow"]
    except Exception:
        import mongomock
        print("MongoDB not reachable - using an in-memory MongoDB stand-in (data resets on restart).")
        return mongomock.MongoClient()["cashflow"]

db = connect()
if db.documents.count_documents({}) == 0:       # first run: load the cleaned CSVs
    for name, coll in [("documents", db.documents), ("transactions", db.transactions), ("data_quality_log", db.quality_log)]:
        coll.insert_many(pd.read_csv(f"data_clean/{name}.csv").fillna("").to_dict("records"))

app = Flask(__name__, static_folder="static", static_url_path="")
KEYS = {"documents": "doc_id", "transactions": "txn_id"}
FIELDS = {"documents": ["doc_id", "kind", "party", "issue_date", "due_date", "amount"],
          "transactions": ["txn_id", "date", "type", "party", "ref_id", "amount", "note"]}

def strip(x): x.pop("_id", None); return x
def all_rows(c): return [strip(x) for x in db[c].find()]

def standard_name(raw):
    """Match a typed name to an existing one so 'ACME ltd' never becomes a new customer."""
    known = {x["party"] for c in KEYS for x in db[c].find()}
    k = norm_key(raw)
    for n in known:
        if difflib.SequenceMatcher(None, norm_key(n), k).ratio() >= 0.85: return n
    return pretty(raw)

def check(c, data, creating):
    out = {f: data.get(f, "") for f in FIELDS[c] if f in data}
    if "party" in out: out["party"] = standard_name(out["party"])
    if "amount" in out:
        try: out["amount"] = round(float(out["amount"]), 2)
        except ValueError: raise ValueError("Amount must be a number.")
        if out["amount"] <= 0: raise ValueError("Amount must be greater than zero.")
    for f in ("issue_date", "due_date", "date"):
        if f in out and pd.isna(pd.to_datetime(out[f], errors="coerce")): raise ValueError(f"'{f}' is not a valid date (use YYYY-MM-DD).")
    key = KEYS[c]
    if creating:
        if not out.get(key): raise ValueError("An ID is required.")
        if db[c].find_one({key: out[key]}): raise ValueError(f"{out[key]} already exists - that would be a duplicate.")
    return out

@app.route("/")
def home(): return send_from_directory("static", "index.html")

@app.get("/api/<c>")
def list_(c):
    if c not in KEYS: return jsonify(error="unknown"), 404
    if c == "documents":
        return jsonify(status_table(all_rows(c), all_rows("transactions"), AS_OF).to_dict("records") if db[c].count_documents({}) else [])
    return jsonify(sorted(all_rows(c), key=lambda r: r["date"]))

@app.post("/api/<c>")
def add(c):
    try:
        row = check(c, request.json, True)
        if c == "documents" and "due_date" not in row: raise ValueError("A due date is required.")
        db[c].insert_one(dict(row)); return jsonify(row), 201
    except ValueError as e: return jsonify(error=str(e)), 400

@app.put("/api/<c>/<rid>")
def update(c, rid):
    try:
        row = check(c, {k: v for k, v in request.json.items() if k != KEYS[c]}, False)
        if not db[c].update_one({KEYS[c]: rid}, {"$set": row}).matched_count: return jsonify(error="Not found"), 404
        return jsonify(row)
    except ValueError as e: return jsonify(error=str(e)), 400

@app.delete("/api/<c>/<rid>")
def delete(c, rid):
    if not db[c].delete_one({KEYS[c]: rid}).deleted_count: return jsonify(error="Not found"), 404
    return jsonify(ok=True)

@app.get("/api/summary")
def summ(): return jsonify(summary(all_rows("documents"), all_rows("transactions"), AS_OF, OPENING))

@app.get("/api/audit/<doc_id>")
def audit(doc_id):
    d = status_table(all_rows("documents"), all_rows("transactions"), AS_OF)
    d = d[d.doc_id == doc_id]
    if d.empty: return jsonify(error=f"No invoice or bill called {doc_id}."), 404
    doc = d.iloc[0].to_dict(); bal, steps = doc["amount"], []
    for t in sorted(db.transactions.find({"ref_id": doc_id}), key=lambda r: r["date"]):
        bal = round(bal - t["amount"], 2)
        steps.append({"date": t["date"], "txn_id": t["txn_id"], "amount": t["amount"], "balance_after": bal})
    notes = [strip(x) for x in db.quality_log.find({"record": doc_id})]
    return jsonify(document=doc, payments=steps, cleaning_notes=notes)

@app.get("/api/quality-log")
def qlog(): return jsonify(all_rows("quality_log"))

if __name__ == "__main__":
    app.run(debug=False, port=int(os.environ.get("PORT", 5000)))
