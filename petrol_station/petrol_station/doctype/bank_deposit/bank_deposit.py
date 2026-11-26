import frappe
from frappe.model.document import Document
from petrol_station.utils import post_journal, cancel_journal, money_account

class BankDeposit(Document):
    def on_submit(self):
        bank = money_account("Bank")
        cash = money_account("Cash")
        self.db_set("journal_entry", post_journal(self.doctype, self.name, self.date,
            [(bank, self.amount, 0), (cash, 0, self.amount)],
            "Cash deposited to bank"), update_modified=False)

    def on_cancel(self):
        cancel_journal(self.get("journal_entry"))
