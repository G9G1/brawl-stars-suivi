"""Lit le profil Brawl Stars et écrit data/profil.json avec l'heure de lecture."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

TAG = "#22RLJU8P0"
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

def main():
    cle = os.environ.get("BRAWL_API_KEY", "").strip()
    if not cle:
        sys.exit("Le secret BRAWL_API_KEY est vide ou absent.")
    j = lire(cle, f"/players/{urllib.parse.quote(TAG)}")
    if not j or not j.get("brawlers"):
        print("Serveur indisponible, prochain essai au passage suivant."); return
    neuf = {"total": j["trophies"], "record": j.get("highestTrophies", j["trophies"]),
            "brawlers": {b["name"]: [b["power"], b["trophies"], b.get("highestTrophies", b["trophies"])] for b in j["brawlers"]}}
    # Cartes en cours : facultatif, la page marche sans.
    try:
        rot = [[e["event"]["mode"], e["event"]["map"], e["endTime"]] for e in lire(cle, "/events/rotation") or [] if e["event"].get("map")]
        if rot: neuf["rotation"] = rot
    except (SystemExit, KeyError, TypeError) as x: print("Cartes en cours indisponibles :", x)
    # Numéros des brawlers, gadgets et pouvoirs : lus une seule fois.
    if not os.path.exists("data/ref.json"):
        try:
            ref = {b["name"]: [b["id"], {g["name"]: g["id"] for g in b.get("gadgets", [])}, {g["name"]: g["id"] for g in b.get("starPowers", [])}] for b in lire(cle, "/brawlers")["items"]}
            os.makedirs("data", exist_ok=True)
            with open("data/ref.json", "w", encoding="utf-8") as f: json.dump(ref, f, ensure_ascii=False)
        except (SystemExit, KeyError, TypeError) as x: print("Numéros indisponibles :", x)
    now = datetime.now(timezone.utc)
    os.makedirs("data", exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump({"maj": now.isoformat(timespec="seconds"), **neuf}, f, ensure_ascii=False)
    print("Mis à jour :", neuf["total"], "trophées")

if __name__ == "__main__": main()
