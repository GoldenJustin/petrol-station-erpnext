import frappe
from frappe.model.document import Document
from frappe.utils import flt
from petrol_station.utils import post_journal, cancel_journal, money_account, account

FUEL_INCOME = {"Petrol": "Petrol Sales", "Diesel": "Diesel Sales", "Kerosene": "Kerosene Sales"}

class FuelSale(Document):
    def validate(self):
        self.amount = flt(self.litres) * flt(self.price)

    def on_submit(self):
        income = account(FUEL_INCOME.get(self.product, "Fuel Sales"), "Income")
        cash = money_account(self.paid_into)
        self.db_set("journal_entry", post_journal(self.doctype, self.name, self.date,
            [(cash, self.amount, 0), (income, 0, self.amount)],
            f"{self.product} sales {flt(self.litres):,.0f} L"), update_modified=False)

    def on_cancel(self):
        cancel_journal(self.get("journal_entry"))
