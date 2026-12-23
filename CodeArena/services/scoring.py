"""Pure score calculations used by self-learning and battle services."""
def time_bonus(base_xp, remaining_seconds, total_seconds):
    if total_seconds <= 0:
        return 0
    if remaining_seconds <= 0:
        return round(base_xp * 0.01)
    return min(round(base_xp * 0.20 * remaining_seconds / total_seconds), round(base_xp * 0.20))


def rank_for(xp, ranks):
    eligible = [r for r in ranks if r["minimum_xp"] <= xp]
    return max(eligible, key=lambda r: r["minimum_xp"]) if eligible else ranks[0]

