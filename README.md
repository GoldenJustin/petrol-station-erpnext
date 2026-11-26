# Petrol Station — ERPNext app

Daily fuel sales, expenses and bank deposits for a filling station, with the
accounting posted automatically. Built for ERPNext v16 on the KODA TECHNOLOGIES company.

## Three screens, plain language

| Screen | What you type | What posts |
|---|---|---|
| **Fuel Sale** | day, fuel item, litres | Dr wallet / Cr `<Fuel> Sales` at the price list rate |
| **Station Expense** | day, what for, amount, paid from | Dr expense account / Cr wallet |
| **Bank Deposit** | day, amount, slip no | Dr Station Bank / Cr cash |

Prices live in **Item Price** on the `Standard Selling` price list, UOM `Litre`.
Fuel items: Petrol, Diesel, Kerosene.

## Install on a site

```bash
bench --site <site> install-app petrol_station
```

If the app cannot be installed (no developer mode), run the scripts in `setup/`
in order — they create the doctypes as custom, the accounts, the Server Scripts
that post the journals, and the workspace.

## Layout

```
petrol_station/
  hooks.py                     app registration + desk tile
  utils.py                     account helpers, journal posting
  doctype/fuel_sale/           item + litres, price from the price list
  doctype/station_expense/     categorised expense
  doctype/bank_deposit/        cash to bank
  workspace/petrol_station/    the desk page
setup/                         runtime installer for a live site
```
