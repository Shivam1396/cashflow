"""Step 3: write output/cashflow_chart.png and output/report.md from the cleaned CSVs."""
import pandas as pd, matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from core import summary, status_table

AS_OF, OPENING = "2026-12-01", 10000.0
docs = pd.read_csv("data_clean/documents.csv").to_dict("records")
txns = pd.read_csv("data_clean/transactions.csv").fillna("").to_dict("records")
s, k = summary(docs, txns, AS_OF, OPENING), None
k = s["kpis"]; m = pd.DataFrame(s["monthly"])
slbmbdfgkbmg
fig, ax = plt.subplots(figsize=(9, 4.8)); x = range(len(m)); w = .38
b1 = ax.bar([i - w/2 for i in x], m["in"], w, color="black", label="Money in")
b2 = ax.bar([i + w/2 for i in x], m["out"], w, color="white", edgecolor="black", hatch="//", label="Money out")
ax.bar_label(b1, fmt="%.0f", fontsize=8); ax.bar_label(b2, fmt="%.0f", fontsize=8)
ax.set_xticks(list(x)); ax.set_xticklabels([f"{pd.Timestamp(v+'-01'):%b %Y}\nnet {n:+,.0f}" for v, n in zip(m.month, m.net)], fontsize=8)
ax.set_ylabel("Amount ($)"); ax.set_title("Monthly cash inflows vs outflows", fontweight="bold"); ax.legend(frameon=False)
for sp in ("top", "right"): ax.spines[sp].set_visible(False)
plt.tight_layout(); plt.savefig("output/cashflow_chart.png", dpi=150)

d = status_table(docs, txns, AS_OF)
late = d[d.status == "overdue"].sort_values("days_overdue", ascending=False)
audit = d[d.doc_id == "INV-1004"].iloc[0]
with open("output/report.md", "w") as f:
    f.write(f"# Cash-flow report (as of {AS_OF})\n\n## Headline numbers\n"
            f"- Cash in: ${k['cash_in']:,.2f}; cash out: ${k['cash_out']:,.2f}; net: ${k['net_cash']:,.2f}\n"
            f"- Cash on hand (assuming ${OPENING:,.0f} opening balance): **${k['cash_on_hand']:,.2f}**\n"
            f"- Receivables outstanding: ${k['ar_outstanding']:,.2f} (overdue ${k['ar_overdue']:,.2f})\n"
            f"- Payables outstanding: ${k['ap_outstanding']:,.2f} (overdue ${k['ap_overdue']:,.2f})\n"
            f"- Position if all receivables collected and payables paid: ${k['after_collecting_and_paying']:,.2f}\n\n"
            "## Overdue items\n| Ref | Who | Due | Days late | Still owed |\n|---|---|---|---|---|\n")
    for _, r in late.iterrows():
        f.write(f"| {r.doc_id} | {r.party} | {r.due_date} | {r.days_overdue} | ${r.outstanding:,.2f} |\n")
    f.write("\n## Monthly flows\n| Month | In | Out | Net | Running |\n|---|---|---|---|---|\n")
    for _, r in m.iterrows():
        f.write(f"| {r.month} | {r['in']:,.2f} | {r.out:,.2f} | {r.net:,.2f} | {r.cumulative:,.2f} |\n")
    f.write(f"\n## Audit trail example: INV-1004\nInvoiced ${audit.amount:,.2f} on {audit.issue_date}, due {audit.due_date}; "
            f"${audit.paid:,.2f} received (T004); ${audit.outstanding:,.2f} still owed, {audit.days_overdue} days late.\n\n"
            "![chart](cashflow_chart.png)\n")
print(open("output/report.md").read())
