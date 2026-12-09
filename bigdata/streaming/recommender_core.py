"""Pure recommendation scoring shared by tests and Spark workers."""
import math


ACTION_GAIN = {'view': 1.0, 'detail': 1.0, 'like': 2.0, 'dislike': -1.5}


def event_gain(action, value=None):
    """Affinity change for one behaviour event: stars 1..5 map to -1.4..+1.4 around the neutral 3."""
    if action == 'rate':
        return (float(value) - 3.0) * 0.7 if value is not None and not math.isnan(float(value)) else 0.0
    return ACTION_GAIN.get(action, 0.0)


def update_affinity(affinity, genres, decay=0.9, gain=1.0):
    result = {genre: score * decay for genre, score in affinity.items()}
    for genre in genres:
        result[genre] = result.get(genre, 0.0) + gain
    return result


def score_candidates(affinity, candidates, watched, similar_boost=None, k=10):
    boost = similar_boost or {}
    ranked = []
    for movie in candidates:
        mid, genres = movie['movieId'], movie['genres']
        if mid in watched:
            continue
        score = sum(affinity.get(g, 0.0) for g in genres) / math.sqrt(max(1, len(genres)))
        score += 0.05 * movie['avg_rating'] + boost.get(mid, 0.0)
        ranked.append((score, movie['n_ratings'], mid))
    ranked.sort(key=lambda row: (-row[0], -row[1], row[2]))
    return [row[2] for row in ranked[:k]]


def build_similar_boost(watched, similar):
    boost = {}
    for mid in watched:
        for item in similar.get(mid, []):
            target = int(item['movieId'])
            boost[target] = boost.get(target, 0.0) + 0.5 * float(item['score'])
    return boost
