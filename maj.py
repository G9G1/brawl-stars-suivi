"""Lit le profil Brawl Stars et écrit data/profil.json s'il a changé."""
import json, os, sys, time, urllib.error, urllib.parse, urllib.request
from datetime import datetime, timezone

TAG = "#22RLJU8P0"
BASE = os.environ.get("BS_BASE", "https://bsproxy.royaleapi.dev/v1")
SORTIE = "data/profil.json"

def lire(cle):
    req = urllib.request.Request(f"{BASE}/players/{urllib.parse.quote(TAG)}",
        headers={"Authorization": f"Bearer {cle}", "Accept": "application/json", "User-Agent": "brawl-stars-suivi"})
    for essai in range(3):
        try:
            with urllib.request.urlopen(req, timeout=20) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):
                sys.exit("Clé refusée : vérifie le secret BRAWL_API_KEY et l'adresse IP 45.79.218.79 sur la clé.")
            if e.code == 404:
                sys.exit("Joueur introuvable : vérifie le tag.")
            print("Réponse", e.code)
        except (OSError, ValueError) as e:
            print("Erreur réseau :", type(e).__name__)
        time.sleep(5 * (essai + 1))
    return None

def main():
    cle = os.environ.get("BRAWL_API_KEY", "").strip()
    if not cle:
        sys.exit("Le secret BRAWL_API_KEY est vide ou absent.")
    j = lire(cle)
    if not j or not j.get("brawlers"):
        print("Serveur indisponible, prochain essai au passage suivant."); return
    neuf = {"total": j["trophies"], "record": j.get("highestTrophies", j["trophies"]),
            "brawlers": {b["name"]: [b["power"], b["trophies"], b.get("highestTrophies", b["trophies"])] for b in j["brawlers"]}}
    now = datetime.now(timezone.utc)
    try:
        with open(SORTIE, encoding="utf-8") as f: vieux = json.load(f)
        age = (now - datetime.fromisoformat(vieux.pop("maj"))).total_seconds()
        if vieux == neuf and age < 6 * 3600:
            print("Rien de nouveau."); return
    except (OSError, ValueError, KeyError): pass
    os.makedirs("data", exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f:
        json.dump({"maj": now.isoformat(timespec="seconds"), **neuf}, f, ensure_ascii=False)
    print("Mis à jour :", neuf["total"], "trophées")

if __name__ == "__main__": main()
