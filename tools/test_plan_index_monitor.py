from datetime import timedelta
import unittest
from plan_index_monitor import ANCHOR, CYCLE, plan

class TestMonitor(unittest.TestCase):
    def test_rotation(self):
        queues = [plan(ANCHOR+timedelta(days=i)) for i in range(CYCLE)]
        prefs = [p for q in queues for p in q['prefecture_ids']]
        self.assertEqual(prefs, list(map(str,range(1,48))))
        self.assertTrue(all(1<=len(q['prefecture_ids'])<=6 and q['include_small'] is True for q in queues))
        self.assertEqual(plan(ANCHOR+timedelta(days=CYCLE)), queues[0])
        self.assertEqual(plan(ANCHOR-timedelta(days=1)), queues[-1])

if __name__=='__main__':
    unittest.main()
