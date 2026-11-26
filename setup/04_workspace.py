import json
import frappe
frappe.init(site="erpnext.kodatechnologies.co.tz"); frappe.connect(); frappe.set_user("Administrator")

# does the price come from the price list now?
fs = frappe.get_doc({"doctype": "Fuel Sale", "date": "2026-11-27", "item": "Diesel",
                     "litres": 300, "paid_into": "Cash"})
fs.insert(ignore_permissions=True); fs.submit(); frappe.db.commit(); fs.reload()
print("sale:", fs.name, "| price pulled:", fs.price, "| amount:", fs.amount, "| JE:", fs.get("journal_entry"))

# workspace with a real layout
blocks = [
 {"type": "header", "data": {"text": '<span class="h4">Petrol Station</span>', "col": 12}},
 {"type": "paragraph", "data": {"text": "Three entries a day. The accounts post themselves, so nobody has to think in debits.", "col": 12}},
 {"type": "header", "data": {"text": '<span class="h6">Daily</span>', "col": 12}},
 {"type": "shortcut", "data": {"shortcut_name": "Fuel sold today", "col": 4}},
 {"type": "shortcut", "data": {"shortcut_name": "Money spent", "col": 4}},
 {"type": "shortcut", "data": {"shortcut_name": "Cash taken to bank", "col": 4}},
 {"type": "header", "data": {"text": '<span class="h6">Reports</span>', "col": 12}},
 {"type": "shortcut", "data": {"shortcut_name": "Profit or loss", "col": 4}},
 {"type": "shortcut", "data": {"shortcut_name": "Money in and out", "col": 4}},
 {"type": "shortcut", "data": {"shortcut_name": "Every transaction", "col": 4}},
 {"type": "header", "data": {"text": '<span class="h6">Set up</span>', "col": 12}},
 {"type": "shortcut", "data": {"shortcut_name": "Fuel items and prices", "col": 4}},
 {"type": "shortcut", "data": {"shortcut_name": "Price lists", "col": 4}},
]
labels = [
 ("Fuel Sale", "DocType", "Fuel sold today"),
 ("Station Expense", "DocType", "Money spent"),
 ("Bank Deposit", "DocType", "Cash taken to bank"),
 ("Profit and Loss Statement", "Report", "Profit or loss"),
 ("Cash Flow", "Report", "Money in and out"),
 ("General Ledger", "Report", "Every transaction"),
 ("Item", "DocType", "Fuel items and prices"),
 ("Price List", "DocType", "Price lists"),
]
w = frappe.get_doc("Workspace", "Petrol Station")
w.content = json.dumps(blocks)
w.set("shortcuts", [])
for link, kind, lbl in labels:
    w.append("shortcuts", {"type": kind, "link_to": link, "label": lbl, "doc_view": "List" if kind == "DocType" else None})
w.set("links", [])
w.append("links", {"type": "Card Break", "label": "Daily", "link_count": 3})
for link, lbl in (("Fuel Sale", "Fuel sold"), ("Station Expense", "Money spent"), ("Bank Deposit", "Banked cash")):
    w.append("links", {"type": "Link", "label": lbl, "link_to": link, "link_type": "DocType"})
w.append("links", {"type": "Card Break", "label": "Reports", "link_count": 3})
for rep in ("Profit and Loss Statement", "Cash Flow", "General Ledger"):
    w.append("links", {"type": "Link", "label": rep, "link_to": rep, "link_type": "Report"})
w.save(ignore_permissions=True)
frappe.db.commit()
print("workspace:", len(w.shortcuts), "shortcuts |", len(w.links), "links")
