import json

import frappe

frappe.init(site="erpnext.kodatechnologies.co.tz")
frappe.connect()
frappe.set_user("Administrator")

HELPERS = '''
def acc(label, root_type, acc_type=None):
    company = "KODA TECHNOLOGIES"
    abbr = frappe.db.get_value("Company", company, "abbr")
    full = label + " - " + abbr
    if frappe.db.exists("Account", full):
        return full
    parent = frappe.db.get_value("Account", {"company": company, "root_type": root_type, "is_group": 1}, "name")
    d = frappe.new_doc("Account")
    d.company = company
    d.account_name = label
    d.parent_account = parent
    d.is_group = 0
    if acc_type:
        d.account_type = acc_type
    d.insert(ignore_permissions=True)
    return d.name


def wallet(kind):
    # self-contained: safe_exec functions cannot see each other
    company = "KODA TECHNOLOGIES"
    abbr = frappe.db.get_value("Company", company, "abbr")
    if kind == "Cash":
        rows = frappe.get_all("Account", filters={"company": company, "account_type": "Cash", "is_group": 0}, pluck="name")
        if rows:
            return rows[0]
    label = "Station Bank" if kind == "Bank" else ("Mobile Money" if kind == "Mobile money" else "Cash")
    full = label + " - " + abbr
    if frappe.db.exists("Account", full):
        return full
    parent = frappe.db.get_value("Account", {"company": company, "root_type": "Asset", "is_group": 1}, "name")
    d = frappe.new_doc("Account")
    d.company = company
    d.account_name = label
    d.parent_account = parent
    d.is_group = 0
    d.account_type = "Bank" if kind == "Bank" else "Cash"
    d.insert(ignore_permissions=True)
    return d.name


def post(doc, lines, remark):
    je = frappe.new_doc("Journal Entry")
    je.voucher_type = "Journal Entry"
    je.company = "KODA TECHNOLOGIES"
    je.posting_date = doc.date
    je.user_remark = remark + " (" + doc.name + ")"
    for account, debit, credit in lines:
        je.append("accounts", {"account": account, "debit_in_account_currency": debit, "credit_in_account_currency": credit})
    je.insert(ignore_permissions=True)
    je.submit()
    frappe.db.set_value(doc.doctype, doc.name, "journal_entry", je.name)
'''

FUEL = HELPERS + '''
amount = float(doc.litres or 0) * float(doc.price or 0)
frappe.db.set_value("Fuel Sale", doc.name, "amount", amount)
income = acc({"Petrol": "Petrol Sales", "Diesel": "Diesel Sales", "Kerosene": "Kerosene Sales"}.get(doc.product, "Petrol Sales"), "Income")
post(doc, [(wallet(doc.paid_into), amount, 0), (income, 0, amount)], "Fuel sold: " + doc.product)
'''

EXPENSE = HELPERS + '''
label = {"Fuel purchase": "Fuel Purchases", "Salary": "Station Salaries", "Rent": "Station Rent",
         "Electricity": "Electricity", "Water": "Water", "Maintenance": "Repairs and Maintenance",
         "Transport": "Other Station Costs", "Licence and fees": "Licences and Fees"}.get(doc.category, "Other Station Costs")
post(doc, [(acc(label, "Expense"), doc.amount, 0), (wallet(doc.paid_from), 0, doc.amount)], "Station expense: " + doc.category)
'''

DEPOSIT = HELPERS + '''
post(doc, [(wallet("Bank"), doc.amount, 0), (wallet("Cash"), 0, doc.amount)], "Cash banked")
'''

for dt_name, code in (("Fuel Sale", FUEL), ("Station Expense", EXPENSE), ("Bank Deposit", DEPOSIT)):
    name = frappe.db.get_value("Server Script", {"reference_doctype": dt_name, "script_type": "DocType Event"}, "name")
    if name:
        frappe.db.set_value("Server Script", name, "script", code)
        print("updated script:", name)
    else:
        frappe.get_doc({"doctype": "Server Script", "name": f"{dt_name} - post to accounts",
                        "script_type": "DocType Event", "doctype_event": "After Submit",
                        "reference_doctype": dt_name, "script": code, "disabled": 0}).insert(ignore_permissions=True)
        print("created script:", dt_name)
frappe.db.commit()

# real end-to-end test
fs = frappe.get_doc({"doctype": "Fuel Sale", "date": "2026-11-27", "product": "Petrol",
                     "litres": 500, "price": 3200, "paid_into": "Cash", "notes": "demo run"})
fs.insert(ignore_permissions=True)
fs.submit()
frappe.db.commit()
fs.reload()
print("sale:", fs.name, "| TZS", fs.amount, "| journal:", fs.get("journal_entry"))
if fs.get("journal_entry"):
    je = frappe.get_doc("Journal Entry", fs.journal_entry)
    print("  lines:", [(a.account, a.debit_in_account_currency, a.credit_in_account_currency) for a in je.accounts])

# workspace with plain-language labels
labels = [("Fuel Sale", "DocType", "Fuel sold today"),
          ("Station Expense", "DocType", "Money spent"),
          ("Bank Deposit", "DocType", "Cash taken to bank"),
          ("Profit and Loss Statement", "Report", "Profit or loss"),
          ("Cash Flow", "Report", "Money in and out"),
          ("General Ledger", "Report", "Every transaction")]
blocks = [{"type": "header", "data": {"text": '<span class="h4">Petrol Station</span>', "col": 12}},
          {"type": "paragraph", "data": {"text": "Fuel sold, money spent, cash banked - the accounts post themselves.", "col": 12}}]
blocks += [{"type": "shortcut", "data": {"shortcut_name": lbl, "col": 4}} for _, _, lbl in labels]

name = "Petrol Station"
w = frappe.get_doc("Workspace", name) if frappe.db.exists("Workspace", name) else frappe.new_doc("Workspace")
w.update({"name": name, "label": name, "title": name, "module": "Accounts", "app": "erpnext",
          "type": "Workspace", "public": 1, "is_hidden": 0, "icon": "fuel",
          "indicator_color": "orange", "sequence_id": 2, "content": json.dumps(blocks)})
w.set("shortcuts", [])
for link, kind, lbl in labels:
    w.append("shortcuts", {"type": kind, "link_to": link, "label": lbl, "doc_view": "List" if kind == "DocType" else None})
w.set("links", [])
w.append("links", {"type": "Card Break", "label": "Daily work", "link_count": 3})
for link in ("Fuel Sale", "Station Expense", "Bank Deposit"):
    w.append("links", {"type": "Link", "label": link, "link_to": link, "link_type": "DocType"})
w.append("links", {"type": "Card Break", "label": "Reports", "link_count": 3})
for rep in ("Profit and Loss Statement", "Cash Flow", "General Ledger"):
    w.append("links", {"type": "Link", "label": rep, "link_to": rep, "link_type": "Report"})
w.save(ignore_permissions=True)
frappe.db.commit()
print("workspace ok:", w.name, "| shortcuts:", len(w.shortcuts))
