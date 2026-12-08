"""End-to-end check against a running stack: register, watch 3 horror movies, wait for streamed recs."""
import sys
import time
import uuid

import httpx

BASE = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8000"
WATCH = [8957, 39446, 103688]  # Saw, Saw II, The Conjuring


def main() -> int:
    c = httpx.Client(base_url=BASE, timeout=15)
    name, pw = f"e2e_{uuid.uuid4().hex[:8]}", "e2e-pass-123"
    assert c.post("/api/auth/register", json={"username": name, "password": pw}).status_code == 201
    token = c.post("/api/auth/login", json={"username": name, "password": pw}).json()["access_token"]
    h = {"Authorization": f"Bearer {token}"}
    first = c.get("/api/recommendations", headers=h).json()
    print("before:", first["source"], [m["title"] for m in first["items"][:3]])
    t0 = time.time()
    for mid in WATCH:
        r = c.post("/api/events", headers=h, json={"movie_id": mid, "action": "view"})
        assert r.status_code == 202, r.text
        time.sleep(1)
    recs = None
    while time.time() - t0 < 40:
        recs = c.get("/api/recommendations", headers=h).json()
        if recs["source"] == "stream" and len(recs["top_genres"]) and recs["top_genres"][0]["score"] >= 2.5:
            break
        time.sleep(1)
    elapsed = time.time() - t0
    horror = sum("Horror" in m["genres"] for m in recs["items"])
    ids = {m["id"] for m in recs["items"]}
    print(f"after {elapsed:.1f}s: source={recs['source']} horror={horror}/{len(recs['items'])} top={recs['top_genres'][:2]}")
    for m in recs["items"]:
        print("  -", m["title"], m["genres"], "poster" if m["poster_url"] else "no-poster")
    ok = recs["source"] == "stream" and horror >= 8 and not (ids & set(WATCH))
    print("RESULT:", "PASS" if ok else "FAIL")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
