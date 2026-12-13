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

    def test_compare_rolling_window(self):
        def snap(day,dates,values):
            return {'local_date':day,'response':{'daily':{'time':dates,'temperature_2m_max':values}}}
        old=snap('2026-12-13',['2026-12-13','2026-12-14','2026-12-15','2026-12-16'],[1,2,3,4])
        new=snap('2026-12-14',['2026-12-14','2026-12-15','2026-12-16','2026-12-17'],[20,3,4,5])
        self.assertEqual(tracker.compare_snapshots(old,new),{'changed':False,'comparable_values':2})
        new['response']['daily']['temperature_2m_max'][2]=5
        self.assertTrue(tracker.compare_snapshots(old,new)['changed'])
        new['response']['daily']['temperature_2m_max'][1:3]=[None,None]
        self.assertIsNone(tracker.compare_snapshots(old,new))
