import json
import pathlib

import frappe

frappe.init(site="erpnext.kodatechnologies.co.tz")
frappe.connect()
frappe.set_user("Administrator")
C = "KODA TECHNOLOGIES"
ABBR = frappe.db.get_value("Company", C, "abbr")
import glob
BASE = pathlib.Path(glob.glob("/tmp/petrol_station_app/**/doctype/fuel_sale", recursive=True)[0]).parent

# 1. doctypes ------------------------------------------------------------
for folder in ("fuel_sale", "station_expense", "bank_deposit"):
    spec = json.loads((BASE / folder / f"{folder}.json").read_text())
    spec["custom"] = 1
    spec["module"] = "Accounts"
    for f in spec.get("fields", []):
        if f.get("options"):
            f["options"] = f["options"].replace("\\n", "\n")
    if not frappe.db.exists("DocType", spec["name"]):
        frappe.get_doc(spec).insert(ignore_permissions=True)
        print("doctype created:", spec["name"])
    else:
        print("doctype exists:", spec["name"])
frappe.db.commit()

# 2. accounts the scripts need ------------------------------------------
def group(root):
    return frappe.db.get_value("Account", {"company": C, "root_type": root, "is_group": 1}, "name")

def ensure(name, root, acc_type=None):
    full = f"{name} - {ABBR}"
    if frappe.db.exists("Account", full):
        return full
    d = frappe.get_doc({"doctype": "Account", "company": C, "account_name": name,
                        "parent_account": group(root), "is_group": 0})
    if acc_type:
        d.account_type = acc_type
    d.insert(ignore_permissions=True)
    return d.name

for nm, root, t in (
    ("Petrol Sales", "Income", None), ("Diesel Sales", "Income", None), ("Kerosene Sales", "Income", None),
    ("Fuel Purchases", "Expense", None), ("Station Salaries", "Expense", None), ("Station Rent", "Expense", None),
    ("Electricity", "Expense", None), ("Water", "Expense", None), ("Repairs and Maintenance", "Expense", None),
    ("Licences and Fees", "Expense", None), ("Other Station Costs", "Expense", None),
    ("Station Bank", "Asset", "Bank"),
):
    ensure(nm, root, t)
frappe.db.commit()
print("accounts ready")

# 3. automation -------------------------------------------------------
COMMON = '''
company = "KODA TECHNOLOGIES"
abbr = frappe.db.get_value("Company", company, "abbr")

def acc(label, root_type, acc_type=None):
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
    if kind == "Bank":
        return acc("Station Bank", "Asset", "Bank")
    if kind == "Mobile money":
        rows = frappe.get_all("Account", filters={"company": company, "account_name": ["like", "%Mobile%"], "is_group": 0}, pluck="name")
        return rows[0] if rows else acc("Mobile Money", "Asset", "Cash")
    return frappe.get_all("Account", filters={"company": company, "account_type": "Cash", "is_group": 0}, pluck="name")[0]

def post(lines, remark):
    je = frappe.new_doc("Journal Entry")
    je.voucher_type = "Journal Entry"
    je.company = company
    je.posting_date = doc.date
    je.user_remark = remark + " (" + doc.name + ")"
    for account, debit, credit in lines:
        je.append("accounts", {"account": account, "debit_in_account_currency": debit, "credit_in_account_currency": credit})
    je.insert(ignore_permissions=True)
    je.submit()
    frappe.db.set_value(doc.doctype, doc.name, "journal_entry", je.name)

'''

FUEL = COMMON + '''
income = acc({"Petrol": "Petrol Sales", "Diesel": "Diesel Sales", "Kerosene": "Kerosene Sales"}.get(doc.product, "Petrol Sales"), "Income")
post([(wallet(doc.paid_into), doc.amount, 0), (income, 0, doc.amount)], "Fuel sold: " + doc.product)
'''

EXPENSE = COMMON + '''
label = {"Fuel purchase": "Fuel Purchases", "Salary": "Station Salaries", "Rent": "Station Rent",
         "Electricity": "Electricity", "Water": "Water", "Maintenance": "Repairs and Maintenance",
         "Transport": "Other Station Costs", "Licence and fees": "Licences and Fees"}.get(doc.category, "Other Station Costs")
post([(acc(label, "Expense"), doc.amount, 0), (wallet(doc.paid_from), 0, doc.amount)], "Station expense: " + doc.category)
'''

DEPOSIT = COMMON + '''
post([(wallet("Bank"), doc.amount, 0), (wallet("Cash"), 0, doc.amount)], "Cash banked")
'''

for dt_name, code in (("Fuel Sale", FUEL), ("Station Expense", EXPENSE), ("Bank Deposit", DEPOSIT)):
    if frappe.db.exists("Server Script", {"reference_doctype": dt_name, "script_type": "DocType Event"}):
        print("script exists:", dt_name)
        continue
    created = False
    for event in ("After Submit", "On Submit", "Submit"):
        try:
            s = frappe.get_doc({
                "doctype": "Server Script", "name": f"{dt_name} - post to accounts",
                "script_type": "DocType Event", "doctype_event": event,
                "reference_doctype": dt_name, "script": code, "disabled": 0,
            })
            s.insert(ignore_permissions=True)
            frappe.db.commit()
            print(f"server script: {dt_name} on {event}")
            created = True
            break
        except Exception as e:
            frappe.db.rollback()
            print("  event", event, "rejected:", str(e)[:90])
    if not created:
        print("FAILED to attach script for", dt_name)
