"""Achievement progress and one-time unlock notifications."""


def refresh_achievements(cur, user_id):
    cur.execute("SELECT battle_wins FROM user_stats WHERE user_id=%s", (user_id,))
    stats = cur.fetchone()
    if not stats:
        return

    cur.execute("SELECT COUNT(*) AS n FROM user_progress WHERE user_id=%s AND status='completed'", (user_id,))
    completed = int(cur.fetchone()["n"])
    cur.execute("SELECT COUNT(*) AS n FROM user_progress up JOIN levels l ON l.id=up.level_id WHERE up.user_id=%s AND up.status='completed' AND l.difficulty_id=6", (user_id,))
    advanced = int(cur.fetchone()["n"])
    brain_wins = _brain_wins(cur, user_id)
    team_wins = _team_wins(cur, user_id)
    cur.execute("SELECT COUNT(*) AS n FROM submissions s JOIN levels l ON l.id=s.problem_id WHERE s.user_id=%s AND s.status='accepted' AND s.xp_awarded>l.base_xp", (user_id,))
    fast_solves = int(cur.fetchone()["n"])

    progress = {
        "first_challenge": completed,
        "five_levels": completed,
        "ten_levels": completed,
        "python_explorer": completed,
        "logic_master": completed,
        "brain_game_winner": brain_wins,
        "first_battle": int(stats["battle_wins"]),
        "team_champion": team_wins,
        "fast_solver": fast_solves,
        "advanced_programmer": advanced,
        "all_levels": completed,
    }
    for code, amount in progress.items():
        cur.execute("SELECT a.id,a.title,a.threshold,ua.progress,ua.unlocked_at FROM achievements a JOIN user_achievements ua ON ua.achievement_id=a.id AND ua.user_id=%s WHERE a.code=%s FOR UPDATE", (user_id, code))
        achievement = cur.fetchone()
        if not achievement:
            continue
        amount = min(int(achievement["threshold"]), amount)
        newly_unlocked = achievement["unlocked_at"] is None and amount >= int(achievement["threshold"])
        cur.execute("UPDATE user_achievements SET progress=%s,unlocked_at=IF(%s,COALESCE(unlocked_at,UTC_TIMESTAMP()),unlocked_at) WHERE user_id=%s AND achievement_id=%s", (amount, amount >= int(achievement["threshold"]), user_id, achievement["id"]))
        if newly_unlocked:
            cur.execute("INSERT INTO notifications(user_id,kind,body,related_id) VALUES(%s,'achievement',%s,%s)", (user_id, f"Achievement unlocked: {achievement['title']}", achievement["id"]))


def _brain_wins(cur, user_id):
    cur.execute("SELECT COUNT(*) AS n FROM mind_game_attempts WHERE user_id=%s AND is_correct=1", (user_id,))
    return int(cur.fetchone()["n"])


def _team_wins(cur, user_id):
    cur.execute("SELECT COUNT(*) AS n FROM matches m JOIN match_players mp ON mp.match_id=m.id WHERE mp.user_id=%s AND m.match_type='2v2' AND mp.team_number=m.winner_team AND m.status='completed'", (user_id,))
    return int(cur.fetchone()["n"])
