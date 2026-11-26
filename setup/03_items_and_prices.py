import json

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_field

frappe.init(site="erpnext.kodatechnologies.co.tz")
frappe.connect()
frappe.set_user("Administrator")
C = "KODA TECHNOLOGIES"

# 1. Litre as a UOM, fuels as items -------------------------------------
if not frappe.db.exists("UOM", "Litre"):
    frappe.get_doc({"doctype": "UOM", "uom_name": "Litre", "must_be_whole_number": 0}).insert(ignore_permissions=True)

price_list = "Standard Selling"
for item, rate in (("Petrol", 3200), ("Diesel", 3100), ("Kerosene", 2900)):
    if not frappe.db.exists("Item", item):
        frappe.get_doc({
            "doctype": "Item", "item_code": item, "item_name": item,
            "item_group": "Products", "stock_uom": "Litre", "is_stock_item": 0,
            "include_item_in_manufacturing": 0,
        }).insert(ignore_permissions=True)
        print("item:", item)

    existing = frappe.db.get_value("Item Price", {"item_code": item, "price_list": price_list}, "name")
    doc = frappe.get_doc("Item Price", existing) if existing else frappe.new_doc("Item Price")
    doc.item_code = item
    doc.price_list = price_list
    doc.uom = "Litre"
    doc.price_list_rate = rate
    doc.selling = 1
    doc.save(ignore_permissions=True)
    print("price:", item, rate, "/ Litre")

# 2. Fuel Sale: sell by item, price comes from the price list -----------
if not frappe.get_meta("Fuel Sale").has_field("item"):
    create_custom_field("Fuel Sale", {
        "fieldname": "item", "label": "Fuel", "fieldtype": "Link", "options": "Item",
        "reqd": 1, "in_list_view": 1, "insert_after": "date",
    })
    print("Fuel Sale.item added")

if not frappe.get_meta("Fuel Sale").has_field("price_list"):
    create_custom_field("Fuel Sale", {
        "fieldname": "price_list", "label": "Price list", "fieldtype": "Link",
        "options": "Price List", "default": price_list, "insert_after": "price",
    })
    print("Fuel Sale.price_list added")

# product dropdown is redundant now that fuel is an item
if frappe.get_meta("Fuel Sale").has_field("product"):
    frappe.db.set_value("DocField", {"parent": "Fuel Sale", "fieldname": "product"}, "hidden", 1)
    frappe.db.set_value("DocField", {"parent": "Fuel Sale", "fieldname": "product"}, "reqd", 0)
frappe.db.commit()

# 3. Server script: item-driven, price list aware -----------------------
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


def item_price(item, price_list):
    rate = frappe.db.get_value("Item Price", {"item_code": item, "price_list": price_list, "selling": 1}, "price_list_rate")
    if not rate:
        rate = frappe.db.get_value("Item Price", {"item_code": item, "selling": 1}, "price_list_rate")
    return rate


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
fuel = doc.item or "Petrol"
rate = doc.price or item_price(fuel, doc.get("price_list") or "Standard Selling")
amount = float(doc.litres or 0) * float(rate or 0)
frappe.db.set_value("Fuel Sale", doc.name, {"amount": amount, "price": rate}, update_modified=False)
income = acc(fuel + " Sales", "Income")
post(doc, [(wallet(doc.paid_into), amount, 0), (income, 0, amount)], "Fuel sold: " + fuel)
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
        print("script updated:", dt_name)
frappe.db.commit()

# income accounts for the fuel items
for f in ("Petrol", "Diesel", "Kerosene"):
    full = f"{f} Sales - KT"
    if not frappe.db.exists("Account", full):
        frappe.get_doc({"doctype": "Account", "company": C, "account_name": f"{f} Sales", "is_group": 0,
                        "parent_account": frappe.db.get_value("Account", {"company": C, "root_type": "Income", "is_group": 1}, "name")}
                       ).insert(ignore_permissions=True)
        print("income account:", full)
frappe.db.commit()
print("done")
