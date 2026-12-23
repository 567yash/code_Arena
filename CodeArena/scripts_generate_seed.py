"""Regenerate the INSERT section in sql/database.sql from authored catalog data."""
from pathlib import Path
from services.catalog import DIFFICULTIES, P, brain_questions

ROOT = Path(__file__).resolve().parent
SQL = ROOT / "sql" / "database.sql"

def v(x):
    if x is None: return "NULL"
    if isinstance(x, bool): return "1" if x else "0"
    if isinstance(x, int): return str(x)
    return "CONVERT(X'" + str(x).encode("utf-8").hex().upper() + "' USING utf8mb4)"

rows = []
for did, name, minutes, xp in DIFFICULTIES:
    rows.append(f"INSERT IGNORE INTO difficulty_categories(id,name,sort_order,time_limit_minutes,base_xp) VALUES({did},{v(name)},{did},{minutes},{xp});")
for p in P:
    d, n = (p["number"] - 1) // 5 + 1, p["number"]
    rows.append(f"INSERT IGNORE INTO levels(id,difficulty_id,title,sort_order,time_limit_seconds,base_xp) VALUES({n},{d},{v(p['title'])},{n},{p['time_limit']*60},{p['base_xp']});")
    example = p["lesson"] + "\n\nExample idea:\n" + p["starter_code"]
    rows.append(f"INSERT IGNORE INTO lessons(id,level_id,body,example_code) VALUES({n},{n},{v(p['lesson'])},{v(p['starter_code'])});")
    rows.append(f"INSERT IGNORE INTO problems(id,level_id,statement,input_format,output_format,constraints_text,starter_code) VALUES({n},{n},{v(p['statement'])},{v(p['input_format'])},{v(p['output_format'])},{v(p['constraints'])},{v(p['starter_code'])});")
    for i, case in enumerate(p["tests"], 1):
        rows.append(f"INSERT IGNORE INTO test_cases(problem_id,case_number,stdin,expected_output,is_hidden) VALUES({n},{i},{v(case['input'])},{v(case['expected'])},{0 if case['visible'] else 1});")

rank_data = [(1,"Bronze",0,"#CD7F32"),(2,"Silver",500,"#C0C8D5"),(3,"Gold",1000,"#F5C451"),(4,"Platinum",2000,"#64D4D2"),(5,"Diamond",3500,"#76A9FF"),(6,"Master",5000,"#B18AFF"),(7,"Grandmaster",7500,"#FF79B7")]
for i,name,xp,color in rank_data:
    rows.append(f"INSERT IGNORE INTO ranks(id,name,minimum_xp,color,sort_order) VALUES({i},{v(name)},{xp},{v(color)},{i});")

achievements = [
 (1,"first_challenge","First Challenge Completed","Complete your first learning challenge.",1,"sparkles"),
 (2,"five_levels","Five Levels Completed","Complete five learning challenges.",5,"layers"),
 (3,"ten_levels","Ten Levels Completed","Complete ten learning challenges.",10,"medal"),
 (4,"python_explorer","Python Explorer","Complete three Python challenges.",3,"compass"),
 (5,"logic_master","Logic Master","Complete fifteen learning challenges.",15,"brain"),
 (6,"brain_game_winner","Brain Game Winner","Answer a Brain Game correctly.",1,"lightbulb"),
 (7,"first_battle","First Battle Victory","Win a coding battle.",1,"swords"),
 (8,"team_champion","Team Champion","Win a 2v2 team battle.",1,"users"),
 (9,"fast_solver","Fast Solver","Complete a challenge with time remaining.",1,"zap"),
 (10,"advanced_programmer","Advanced Programmer","Complete an advanced challenge.",1,"code"),
 (11,"all_levels","All Levels Completed","Complete all 30 learning challenges.",30,"crown")]
for i,code,title,desc,threshold,icon in achievements:
    rows.append(f"INSERT IGNORE INTO achievements(id,code,title,description,threshold,icon) VALUES({i},{v(code)},{v(title)},{v(desc)},{threshold},{v(icon)});")

for qid,q in enumerate(brain_questions(),1):
    rows.append(f"INSERT IGNORE INTO mind_games(id,problem_id,question,explanation,variant) VALUES({qid},{q['problem']},{v(q['question'])},{v(q['explanation'])},{q['variant']});")
    for opt,text in enumerate(q["options"],1):
        rows.append(f"INSERT IGNORE INTO mind_game_options(id,mind_game_id,option_number,option_text,is_correct) VALUES({qid*4+opt-4},{qid},{opt},{v(text)},{opt-1==q['correct_index']});")

existing = SQL.read_text(encoding="utf-8")
marker = "-- Educational seed records (authored source: services/catalog.py)."
head = existing.split(marker)[0]
SQL.write_text(head + "-- Educational seed records (authored source: services/catalog.py).\n" + "\n".join(rows) + "\n", encoding="utf-8")
print(f"Wrote {len(rows)} idempotent seed statements.")
