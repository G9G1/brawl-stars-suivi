"""Garde l'historique des parties dans data/parties.json. Aucun nom ni tag d'autre joueur n'est enregistré."""
import json, os
from datetime import datetime, timezone

SORTIE = "data/parties.json"
MAX = 4000

def simple(b, tag):
    """[heure, mode, carte, type, résultat V/N/D ou rang, trophées, brawler, niveau, trophées du brawler, étoile, durée, [coéquipiers], [[ennemi, niveau]...]]"""
    ev, ba = b.get("event") or {}, b.get("battle") or {}
    t = int(datetime.strptime(b["battleTime"], "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc).timestamp())
    eq = ba.get("teams") or [[p] for p in ba.get("players") or []]
    ma = next((e for e in eq if any(p.get("tag") == tag for p in e)), None)
    if not ma: return None
    moi = next(p for p in ma if p.get("tag") == tag)
    br = lambda p: p.get("brawler") or (p.get("brawlers") or [{}])[0]
    m = br(moi)
    if not m.get("name"): return None
    res = {"victory": "V", "draw": "N", "defeat": "D"}.get(ba.get("result"), ba.get("rank"))
    if res is None: return None
    d = ba.get("trophyChange")
    if d is None and moi.get("brawlers"): d = sum(x.get("trophyChange", 0) for x in moi["brawlers"])
    return [t, ba.get("mode") or ev.get("mode") or "", ev.get("map") or "", ba.get("type") or "", res, d or 0, m["name"], m.get("power", 0),
            m.get("trophies", 0), int((ba.get("starPlayer") or {}).get("tag") == tag), ba.get("duration") or 0,
            [br(p).get("name", "") for p in ma if p is not moi], [[br(p).get("name", ""), br(p).get("power", 0)] for e in eq if e is not ma for p in e]]

def ajouter(items, tag):
    """Fusionne les nouvelles parties. Renvoie l'heure de la dernière, ou 0."""
    try:
        with open(SORTIE, encoding="utf-8") as f: L = json.load(f)
    except (OSError, ValueError): L = []
    vues, n = {p[0] for p in L}, 0
    for b in items or []:
        try: p = simple(b, tag)
        except (KeyError, ValueError, TypeError, AttributeError) as x: print("Partie ignorée :", type(x).__name__); continue
        if p and p[0] not in vues: L.append(p); vues.add(p[0]); n += 1
    if n:
        L = sorted(L, key=lambda p: p[0])[-MAX:]
        os.makedirs("data", exist_ok=True)
        with open(SORTIE, "w", encoding="utf-8") as f: json.dump(L, f, ensure_ascii=False, separators=(",", ":"))
    print("Parties ajoutées :", n, "- total :", len(L))
    return L[-1][0] if L else 0
