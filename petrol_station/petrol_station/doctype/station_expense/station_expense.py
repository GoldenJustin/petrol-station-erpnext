import frappe
from frappe.model.document import Document
from petrol_station.utils import post_journal, cancel_journal, money_account, account

EXPENSE_ACCOUNT = {
    "Fuel purchase": "Fuel Purchases", "Salary": "Station Salaries", "Rent": "Station Rent",
    "Electricity": "Electricity", "Water": "Water", "Maintenance": "Repairs and Maintenance",
    "Transport": "Transport", "Licence and fees": "Licences and Fees", "Other": "Other Station Costs",
}

class StationExpense(Document):
    def on_submit(self):
        expense = account(EXPENSE_ACCOUNT.get(self.category, "Other Station Costs"), "Expense")
        cash = money_account(self.paid_from)
        self.db_set("journal_entry", post_journal(self.doctype, self.name, self.date,
            [(expense, self.amount, 0), (cash, 0, self.amount)],
            f"Expense: {self.category}"), update_modified=False)

    def on_cancel(self):
        cancel_journal(self.get("journal_entry"))
