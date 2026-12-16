"""Exact cash-flow arithmetic independent of Django or provider credentials."""
from decimal import Decimal

CATEGORIES = {'income': ('crop_sales','other_income'), 'expense': ('seeds','fertilizer','labor','irrigation','equipment','transport','other_expense')}

def summarize(entries):
    totals = {'income': Decimal('0.00'), 'expense': Decimal('0.00')}
    months = {}
    for row in entries:
        kind, amount = row['kind'], Decimal(str(row['amount']))
        totals[kind] += amount
        month = str(row['date'])[:7]
        bucket = months.setdefault(month, {'income': Decimal('0.00'), 'expense': Decimal('0.00')})
        bucket[kind] += amount
    def cash(v):
        return {**{k: format(x,'.2f') for k,x in v.items()}, 'net': format(v['income']-v['expense'],'.2f')}
    return {'totals':cash(totals),'monthly':[{'month':m,**cash(v)} for m,v in sorted(months.items())]}
