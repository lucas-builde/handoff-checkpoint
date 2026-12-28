import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from src.billing import Item, invoice_total, refund


class TestBilling(unittest.TestCase):
    def test_total(self):
        self.assertEqual(invoice_total([Item(0.335), Item(0.335)]), 0.68)

    def test_full_refund(self):
        items = [Item(0.335), Item(0.335)]
        self.assertEqual(refund(items, items), 0.68)


if __name__ == "__main__":
    unittest.main()
