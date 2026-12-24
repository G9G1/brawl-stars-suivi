"""Mesure anonyme : à quel niveau de puissance les brawlers montent-ils ? N'affiche que des totaux, aucun nom ni tag."""
import json, os, time, urllib.error, urllib.parse, urllib.request
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
CLE, BASE, D = os.environ["BRAWL_API_KEY"], "https://bsproxy.royaleapi.dev/v1", time.time()
def lire(tag, suite=""):
    for e in range(2):
        try:
            q = urllib.request.Request(BASE + "/players/" + urllib.parse.quote(tag) + suite, headers={"Authorization": "Bearer " + CLE, "User-Agent": "brawl-stars-suivi"})
            with urllib.request.urlopen(q, timeout=15) as r: return json.load(r)
        except urllib.error.HTTPError as x:
            if x.code == 429: time.sleep(4)
            else: return None
        except (OSError, ValueError): time.sleep(1)
def tous(f, L, n=5):
    with ThreadPoolExecutor(n) as p: return [r for r in p.map(f, L) if r]
def eq(ba): return ba.get("teams") or [[p] for p in ba.get("players") or []]
vus, front, combats = {"#22RLJU8P0"}, ["#22RLJU8P0"], {}
G = defaultdict(lambda: [0, 0, 0, 0]); lg = lambda t: min(t // 250, 4)
for tour in range(3):
    if tour: front = front[:[0, 130, 330][tour]]
    suiv = []
    for tag, j in zip(front, list(ThreadPoolExecutor(5).map(lambda t: lire(t, "/battlelog"), front))):
        for b in (j or {}).get("items", []):
            ba = b.get("battle") or {}
            if ba.get("type") != "ranked": continue
            T = eq(ba); ps = [p for e in T for p in e]
            if any(not (p.get("brawler") or {}).get("power") for p in ps): continue
            ma = next((i for i, e in enumerate(T) if any(p["tag"] == tag for p in e)), None)
            if ma is None: continue
            moi = next(p for p in T[ma] if p["tag"] == tag); d = ba.get("trophyChange")
            for p in ps:
                if p["tag"] not in vus: vus.add(p["tag"]); suiv.append(p["tag"])
            solo = "result" not in ba; k = (b["battleTime"], tuple(sorted(p["tag"] for p in ps)))
            if d:
                g = G[(("survie" if solo else "equipe"), lg(moi["brawler"]["trophies"]))]
                g[0 if d > 0 else 2] += 1; g[1 if d > 0 else 3] += d
            if k in combats: continue
            if not solo and len(T) == 2:
                r = ba["result"]
                if r == "draw": continue
                combats[k] = ("e", [(p["brawler"]["power"], p["brawler"]["trophies"], (i == ma) == (r == "victory"), p["tag"] == tag) for i, e in enumerate(T) for p in e])
            else: combats[k] = ("s", [(p["brawler"]["power"], p["brawler"]["trophies"], i < len(T) / 2, p["tag"] == tag) for i, e in enumerate(T) for p in e])
    front = suiv; print("tour", tour, "joueurs", len(vus), "parties", len(combats), round(time.time() - D), "s", flush=True)
print("GAIN MOYEN mode,palier: victoires gain defaites perte")
for k, g in sorted(G.items()): print(k, g[0], round(g[1] / max(1, g[0]), 1), g[2], round(g[3] / max(1, g[2]), 1))
W = defaultdict(lambda: [0, 0])
for m, L in combats.values():
    for po, tr, v, moi in L:
        if moi: continue
        w = W[(m, lg(tr), po if po >= 7 else 6)]; w[0] += 1; w[1] += v
print("REUSSITE mode palier niveau: parties %")
for k, w in sorted(W.items()): print(k, w[0], round(100 * w[1] / w[0], 1))
P = tous(lire, list(vus)[:900])
print("PROFILS", len(P), round(time.time() - D), "s")
def a(b, k): return len(b.get(k) or [])
for nom, F in (("tous", P), ("20-45k", [p for p in P if 20000 <= p["trophies"] <= 45000])):
    print("==", nom, len(F), "joueurs"); Z = defaultdict(lambda: [0] * 7)
    for p in F:
        for b in p["brawlers"]:
            t, n = b["trophies"], b["power"]
            if n < 7: continue
            z = Z[(n, "1000+" if t >= 1000 else "750-999" if t >= 750 else "500-749" if t >= 500 else "250-499" if t >= 250 else "0-249")]
            z[0] += 1; z[1] += a(b, "gadgets") > 0; z[2] += a(b, "starPowers") > 0; z[3] += a(b, "gears") > 0; z[4] += a(b, "gears") > 1; z[5] += a(b, "hyperCharges") > 0
            z[6] += a(b, "gadgets") == 0 and a(b, "starPowers") == 0 and a(b, "gears") == 0
    print("niveau palier nombre | % gadget, pouvoir star, 1 equipement, 2 equipements, hypercharge, rien")
    for k in sorted(Z): z = Z[k]; print(k, z[0], "|", *[round(100 * v / z[0]) for v in z[1:]])
