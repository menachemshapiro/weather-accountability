import unittest, tempfile
from pathlib import Path
import tracker

class TrackerTests(unittest.TestCase):
    def test_daily_missing(self):
        rows=list(tracker.daily_rows({'daily':{'time':['2026-12-13'],'temperature_2m_max':[12]}}))
        self.assertEqual(rows[0]['high'],12)
        self.assertIsNone(rows[0]['precip'])
    def test_immutable(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'x.json'
            tracker.dump(p,{'a':1},True)
            tracker.dump(p,{'a':2},True)
            self.assertEqual(tracker.load(p),{'a':1})
    def test_numbers(self):
        self.assertTrue(tracker.number(0))
        for x in (None,True,float('nan'),float('inf')):
            self.assertFalse(tracker.number(x))
