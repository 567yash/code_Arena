import unittest
from services.catalog import P, DIFFICULTIES, brain_questions
from tests.reference_solutions import solve

def norm(value):
    return '\n'.join(line.rstrip() for line in value.strip().splitlines())

class LearningCatalogTests(unittest.TestCase):
    def test_catalog_sizes_and_grouping(self):
        self.assertEqual(len(P),30)
        self.assertEqual(len(DIFFICULTIES),6)
        self.assertEqual([sum(1 for p in P if p['difficulty']==i) for i in range(1,7)],[5]*6)
        self.assertEqual(sum(len(p['tests']) for p in P),150)
        self.assertEqual(sum(sum(c['visible'] for c in p['tests']) for p in P),30)
    def test_every_expected_case_matches_reference_solution(self):
        failures=[]
        for p in P:
            for index,case in enumerate(p['tests'],1):
                actual=solve(p['number'],case['input'])
                if norm(actual)!=norm(case['expected']): failures.append((p['number'],index,case['expected'],actual))
        self.assertEqual(failures,[])
    def test_brain_game_counts(self):
        questions=brain_questions()
        self.assertEqual(len(questions),90)
        self.assertEqual(sum(len(q['options']) for q in questions),360)
        self.assertTrue(all(len(q['options'])==4 and 0<=q['correct_index']<4 for q in questions))

