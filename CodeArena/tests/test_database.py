import unittest
from pathlib import Path

class SchemaTests(unittest.TestCase):
    def test_schema_is_mysql_non_destructive_and_has_all_required_tables(self):
        sql=(Path(__file__).resolve().parents[1]/'sql'/'database.sql').read_text(encoding='utf-8')
        tables=['users','user_stats','user_preferences','difficulty_categories','levels','lessons','problems','test_cases','user_progress','submissions','code_drafts','challenge_timers','mind_games','mind_game_options','mind_game_attempts','rewards','xp_transactions','ranks','achievements','user_achievements','friends','teams','team_members','matches','match_players','battle_submissions','battle_invites','notifications']
        for table in tables:self.assertIn(f'CREATE TABLE IF NOT EXISTS {table}',sql)
        self.assertNotIn('DROP TABLE',sql.upper())
        self.assertIn('ENGINE=InnoDB',sql)
    def test_sql_contains_full_seed_counts(self):
        sql=(Path(__file__).resolve().parents[1]/'sql'/'database.sql').read_text(encoding='utf-8')
        self.assertEqual(sql.count('INSERT IGNORE INTO levels('),30)
        self.assertEqual(sql.count('INSERT IGNORE INTO lessons('),30)
        self.assertEqual(sql.count('INSERT IGNORE INTO problems('),30)
        self.assertEqual(sql.count('INSERT IGNORE INTO test_cases('),150)
        self.assertEqual(sql.count('INSERT IGNORE INTO mind_games('),90)
        self.assertEqual(sql.count('INSERT IGNORE INTO mind_game_options('),360)

