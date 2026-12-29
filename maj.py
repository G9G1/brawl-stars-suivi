"""Lit le profil Brawl Stars et écrit data/profil.json avec l'heure de lecture."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone
import classement, parties, plan

TAG = "#Q29JRQRRL"
PREMIER = "#22RLJU8P0"  # compte suivi jusqu'au 28 décembre 2026, avant que le tag soit noté dans le profil
BASE = os.environ.get("BS_BASE", "https://bsproxy.royaleapi.dev/v1")
SORTIE = "data/profil.json"

def lire(cle, chemin):
    req = urllib.request.Request(BASE + chemin,
        headers={"Authorization": f"Bearer {cle}", "Accept": "application/json", "User-Agent": "brawl-stars-suivi"})
    for essai in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit("Clé refusée : vérifie le secret BRAWL_API_KEY et l'adresse IP 45.79.218.79 sur la clé.")
            if e.code == 404:
                sys.exit("Introuvable : " + chemin)
            print("Réponse", e.code)
        except (OSError, ValueError) as e:
            print("Erreur réseau :", type(e).__name__)
        time.sleep(5 * (essai + 1))
    return None

def heure(s): return datetime.strptime(s, "%Y%m%dT%H%M%S.%fZ").replace(tzinfo=timezone.utc).timestamp()

def change_compte():
    """Si TAG a changé, met de côté les données de l'ancien compte et reprend celles du nouveau s'il a déjà été suivi."""
    try:
        with open(SORTIE, encoding="utf-8") as f: v = json.load(f)
    except (OSError, ValueError): return
    avant = v.get("compte", PREMIER)
    if avant == TAG: return
    for n in ("profil.json", "parties.json", "plan.json"):
        ici, garde, reprise = "data/" + n, f"data/{avant[1:]}-{n}", f"data/{TAG[1:]}-{n}"
        if os.path.exists(ici): os.replace(ici, garde)
        if os.path.exists(reprise): os.replace(reprise, ici)
    if not os.path.exists(SORTIE):  # les cartes déjà vues en jeu servent à tous les comptes
        with open(SORTIE, "w", encoding="utf-8") as f: json.dump({"vues": v.get("vues", [])}, f, ensure_ascii=False)
    print("Compte changé.")

def deja_vues(rotation, t):
    """[[mode, carte, dernière heure en jeu]] des cartes vues en rotation depuis 60 jours."""
    try:
        with open(SORTIE, encoding="utf-8") as f: v = {(m, c): h for m, c, h in json.load(f).get("vues", [])}
    except (OSError, ValueError): v = {}
    v.update({(m, c): t for m, c, *_ in rotation})
    return [[m, c, h] for (m, c), h in v.items() if t - h < 60 * 86400]

def historique(total, t):
    """Points [heure, trophées] : un nouveau point quand le total change, 1 500 au plus."""
    try:
        with open(SORTIE, encoding="utf-8") as f: h = json.load(f)["histo"]
    except (OSError, ValueError, KeyError):
        h = []
    if h and h[-1][1] == total:
        if len(h) > 1 and h[-2][1] == total: h[-1][0] = t
        else: h.append([t, total])
    else: h.append([t, total])
    if len(h) > 1500: h = h[:-1000:2] + h[-1000:]
    return h

def nouveaux(noms, t):
    """{nom: heure} des brawlers débloqués depuis moins de 21 jours."""
    try:
        with open(SORTIE, encoding="utf-8") as f: v = json.load(f)
        avant, n = v["brawlers"], v.get("neufs", {})
    except (OSError, ValueError, KeyError): return {}
    n = {k: h for k, h in n.items() if t - h < 21 * 86400}
    if avant: n.update({k: t for k in noms if k not in avant})
    return n

def a_zero(brawlers, t):
    """{nom: dernière heure vue à 0 trophée}, gardé 21 jours."""
    try:
        with open(SORTIE, encoding="utf-8") as f: v = json.load(f).get("zeros", {})
    except (OSError, ValueError): v = {}
    v = {k: h for k, h in v.items() if t - h < 21 * 86400}
    v.update({k: t for k, b in brawlers.items() if b[1] == 0})
    return v

def main():
    cle = os.environ.get("BRAWL_API_KEY", "").strip()
    if not cle:
        sys.exit("Le secret BRAWL_API_KEY est vide ou absent.")
    j = lire(cle, f"/players/{urllib.parse.quote(TAG)}")
    if not j or not j.get("brawlers"):
        print("Serveur indisponible, prochain essai au passage suivant."); return
    change_compte()
    neuf = {"compte": TAG, "total": j["trophies"], "record": j.get("highestTrophies", j["trophies"]),
            "brawlers": {b["name"]: [b["power"], b["trophies"], b.get("highestTrophies", b["trophies"]),
                [g["id"] for g in b.get("gadgets", [])], [g["id"] for g in b.get("starPowers", [])],
                [g["id"] - 62000000 for g in b.get("gears", [])], len(b.get("hyperCharges", []))] for b in j["brawlers"]}}
    # Cartes en cours : facultatif, la page marche sans.
    try:
        # Les créneaux de quelques heures (événements spéciaux) n'apparaissent pas dans le menu du jeu.
        rot = [[e["event"]["mode"], e["event"]["map"], e["endTime"], e["event"].get("id")] for e in lire(cle, "/events/rotation") or []
               if e["event"].get("map") and heure(e["endTime"]) - heure(e["startTime"]) >= 12 * 3600]
        if rot: neuf["rotation"] = rot
    except (SystemExit, KeyError, TypeError, ValueError) as x: print("Cartes en cours indisponibles :", x)
    now = datetime.now(timezone.utc)
    neuf["vues"] = deja_vues(neuf.get("rotation", []), int(now.timestamp()))
    neuf["histo"] = historique(j["trophies"], int(now.timestamp()))
    neuf["neufs"] = nouveaux(neuf["brawlers"], int(now.timestamp()))
    os.makedirs("data", exist_ok=True)
    neuf["zeros"] = a_zero(neuf["brawlers"], int(now.timestamp()))
    # Parties jouées : facultatif aussi.
    jouees = []
    try:
        jouees = parties.ajouter((lire(cle, f"/players/{urllib.parse.quote(TAG)}/battlelog") or {}).get("items"), TAG)
        neuf["part"] = jouees[-1][0] if jouees else 0
    except (SystemExit, OSError) as x: print("Parties indisponibles :", x)
    neuf["clas"] = classement.actualiser(now.timestamp())
    try: neuf["plan"] = plan.actualiser(neuf["brawlers"], jouees, int(now.timestamp()))
    except Exception as x: print("Plan non calculé :", type(x).__name__, x)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump({"maj": now.isoformat(timespec="seconds"), **neuf}, f, ensure_ascii=False)
    print("Profil lu.")

if __name__ == "__main__": main()
