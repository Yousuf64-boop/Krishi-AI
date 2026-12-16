from unittest import TestCase
from predictor.ledger_core import summarize

class LedgerCoreTests(TestCase):
    def test_empty(self):
        self.assertEqual(summarize([]), {'totals':{'income':'0.00','expense':'0.00','net':'0.00'},'monthly':[]})
    def test_decimal_exact(self):
        rows=[{'date':'2026-01-01','kind':'income','amount':'0.10'},{'date':'2026-01-02','kind':'income','amount':'0.20'},{'date':'2026-01-03','kind':'expense','amount':'0.01'}]
        self.assertEqual(summarize(rows)['totals'],{'income':'0.30','expense':'0.01','net':'0.29'})
    def test_month_order_and_loss(self):
        rows=[{'date':'2026-02-01','kind':'expense','amount':'50.00'},{'date':'2026-01-31','kind':'income','amount':'10.00'}]
        result=summarize(rows)
        self.assertEqual(result['totals']['net'],'-40.00')
        self.assertEqual([m['month'] for m in result['monthly']],['2026-01','2026-02'])
        self.assertEqual(result['monthly'][1]['net'],'-50.00')
