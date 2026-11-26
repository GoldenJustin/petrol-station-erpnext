import frappe
from frappe.utils import flt

COMPANY = "KODA TECHNOLOGIES"

def _abbr():
    return frappe.db.get_value("Company", COMPANY, "abbr")

def account(account_name, root_type, acc_type=None):
    """Find or create a leaf account with a plain-language name."""
    abbr = _abbr()
    full = f"{account_name} - {abbr}"
    if frappe.db.exists("Account", full):
        return full
    parent = frappe.db.get_value("Account", {"company": COMPANY, "root_type": root_type, "is_group": 1}, "name")
    doc = frappe.get_doc({"doctype": "Account", "company": COMPANY, "account_name": account_name,
                          "parent_account": parent, "is_group": 0, **({"account_type": acc_type} if acc_type else {})})
    doc.insert(ignore_permissions=True)
    return doc.name

def money_account(kind):
    if kind == "Bank":
        return account("Station Bank", "Asset", "Bank")
    if kind == "Mobile money":
        acc = frappe.get_all("Account", filters={"company": COMPANY, "account_name": ["like", "%Mobile%"], "is_group": 0}, pluck="name")
        return acc[0] if acc else account("Mobile Money", "Asset", "Cash")
    return frappe.get_all("Account", filters={"company": COMPANY, "account_type": "Cash", "is_group": 0}, pluck="name")[0]

def post_journal(ref_dt, ref_name, date, lines, remark):
    """Create and submit a balanced Journal Entry; returns its name."""
    frappe.flags.ignore_permissions = True
    je = frappe.get_doc({
        "doctype": "Journal Entry",
        "voucher_type": "Journal Entry",
        "company": COMPANY,
        "posting_date": date,
        "user_remark": f"{remark} ({ref_dt} {ref_name})",
        "accounts": [{"account": a, "debit_in_account_currency": flt(dr), "credit_in_account_currency": flt(cr)} for a, dr, cr in lines],
    })
    je.insert(ignore_permissions=True)
    je.submit()
    frappe.flags.ignore_permissions = False
    return je.name

def cancel_journal(je_name):
    if je_name and frappe.db.exists("Journal Entry", je_name):
        je = frappe.get_doc("Journal Entry", je_name)
        if je.docstatus == 1:
            je.cancel()
