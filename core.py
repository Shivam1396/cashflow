"""Summary maths shared by the web app and the report script."""
import json
import pandas as pd

def _records(df):
    return json.loads(df.to_json(orient="records"))

def status_table(docs, txns, as_of):
    d = pd.DataFrame(docs)
    t = pd.DataFrame(txns)
    paid = t[t.ref_id != ""].groupby("ref_id").amount.sum() if len(t) else pd.Series(dtype=float)
    d["paid"] = d.doc_id.map(paid).fillna(0).round(2)
    d["outstanding"] = (d.amount - d.paid).round(2)
    asof, due = pd.Timestamp(as_of), pd.to_datetime(d.due_date)
    d["days_overdue"] = (asof - due).dt.days.clip(lower=0) 
    d["status"] = "open"
    d.loc[d.outstanding <= 0.005, "status"] = "paid"
    d.loc[(d.outstanding > 0.005) & (due < asof), "status"] = "overdue"
    return d
 fvvlnafknjafnjfjajfjbahbvasbvjkabsjkbasjkbvkjasbjasvjaskjbjaksbjabsjv
def monthly(txns):
    t = pd.DataFrame(txns)
    t["month"] = t.date.str[:7]
    t["flow"] = t.type.map({"receipt": "in", "payment": "out", "expense": "out"})
    m = t.pivot_table(index="month", columns="flow", values="amount", aggfunc="sum", fill_value=0)
    for c in ("in", "out"):
        if c not in m:
            m[c] = 0.0
    m["net"] = m["in"] - m["out"]
    m["cumulative"] = m["net"].cumsum()
    return m.round(2).reset_index()

def aging(d):
    o = d[d.outstanding > 0.005]
    bins = {"Not yet due": o.days_overdue == 0, "1-30 days late": o.days_overdue.between(1, 30),
            "31-60 days late": o.days_overdue.between(31, 60), "60+ days late": o.days_overdue > 60}
    return [{"bucket": k, "amount": round(float(o[v].outstanding.sum()), 2), "count": int(v.sum())}
            for k, v in bins.items()]

def summary(docs, txns, as_of, opening=0.0):
    d, m = status_table(docs, txns, as_of), monthly(txns)
    ar, ap = d[d.kind == "AR"], d[d.kind == "AP"]
    late = lambda x: x[x.status == "overdue"]
    k = {"cash_in": round(float(m["in"].sum()), 2), "cash_out": round(float(m["out"].sum()), 2),
         "net_cash": round(float(m["net"].sum()), 2),
         "ar_outstanding": round(float(ar.outstanding.sum()), 2), "ar_overdue": round(float(late(ar).outstanding.sum()), 2),
         "ar_overdue_count": int(len(late(ar))),
         "ap_outstanding": round(float(ap.outstanding.sum()), 2), "ap_overdue": round(float(late(ap).outstanding.sum()), 2),
         "ap_overdue_count": int(len(late(ap)))}
    k["opening_balance"] = opening
    k["cash_on_hand"] = round(opening + k["net_cash"], 2)
    k["after_collecting_and_paying"] = round(k["cash_on_hand"] + k["ar_outstanding"] - k["ap_outstanding"], 2)
    return {"as_of": as_of, "kpis": k, "monthly": _records(m), "aging_ar": aging(ar), "aging_ap": aging(ap),
            "overdue_ar": _records(late(ar).sort_values("days_overdue", ascending=False)),
            "overdue_ap": _records(late(ap).sort_values("days_overdue", ascending=False))}
