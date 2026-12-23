import unittest
from services.scoring import time_bonus,rank_for

class ScoringTests(unittest.TestCase):
    def test_live_timer_bonus_is_capped_at_twenty_percent(self):
        self.assertEqual(time_bonus(100,300,300),20)
        self.assertEqual(time_bonus(100,150,300),10)
        self.assertEqual(time_bonus(100,0,300),1)
    def test_rank_selection(self):
        ranks=[{'name':'Bronze','minimum_xp':0},{'name':'Silver','minimum_xp':500}]
        self.assertEqual(rank_for(499,ranks)['name'],'Bronze')
        self.assertEqual(rank_for(500,ranks)['name'],'Silver')

