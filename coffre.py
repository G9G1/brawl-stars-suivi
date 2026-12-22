"""Chiffre les données avant publication (gzip puis AES-256-GCM).

La clé des données est tirée du secret BRAWL_API_KEY : elle n'est écrite nulle part en clair.
Le navigateur la reçoit emballée pour sa clé publique (RSA-OAEP), et la clé privée
correspondante est elle-même chiffrée par le mot de passe.

  python3 coffre.py ouvre     déchiffre data/*.json sur place, avant maj.py
  python3 coffre.py ferme     rechiffre data/*.json, après maj.py
  python3 coffre.py acces     vérifie COFFRE et écrit acces.json
"""
import base64, glob, gzip, hashlib, hmac, json, os, sys
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

MARQUE = ".chiffre"
b64 = lambda b: base64.b64encode(b).decode()
oct_ = lambda s: base64.b64decode(s, validate=True)

def cle_donnees():
    s = os.environ.get("BRAWL_API_KEY", "").strip()
    if not s: sys.exit("Le secret BRAWL_API_KEY est vide ou absent.")
    return hmac.new(s.encode(), b"brawl-stars-suivi/donnees/v1", hashlib.sha256).digest()

def chiffrer(cle, nom, clair):
    iv = os.urandom(12)
    return json.dumps({"x": 1, "iv": b64(iv), "c": b64(AESGCM(cle).encrypt(iv, gzip.compress(clair, 9), nom.encode()))})

def dechiffrer(cle, nom, j):
    return gzip.decompress(AESGCM(cle).decrypt(oct_(j["iv"]), oct_(j["c"]), nom.encode()))

def ouvre():
    cle = cle_donnees()
    for f in glob.glob("data/*.json"):
        with open(f, encoding="utf-8") as h: j = json.load(h)
        if not (isinstance(j, dict) and j.get("x") == 1): continue
        open(MARQUE, "w").close()
        try: clair = dechiffrer(cle, os.path.basename(f), j)
        except InvalidTag: sys.exit("Données illisibles avec cette clé : rien n'est changé.")
        with open(f, "wb") as h: h.write(clair)

def acces_pret():
    try:
        with open("acces.json", encoding="utf-8") as h: return bool(json.load(h).get("k"))
    except (OSError, ValueError, AttributeError): return False

def ferme():
    if not (os.path.exists(MARQUE) or acces_pret()): return
    cle = cle_donnees()
    for f in glob.glob("data/*.json"):
        with open(f, "rb") as h: clair = h.read()
        with open(f, "w", encoding="utf-8") as h: h.write(chiffrer(cle, os.path.basename(f), clair))

def acces(texte):
    if texte.strip() == "vide": return {}  # remise à zéro ; les données restent chiffrées
    try:
        c = json.loads(texte)
        assert set(c) == {"v", "n", "sel", "iv", "c", "pub"} and c["v"] == 2
        assert type(c["n"]) is int and 1_000_000 <= c["n"] <= 5_000_000
        assert len(oct_(c["sel"])) == 16 and len(oct_(c["iv"])) == 12 and 1000 <= len(oct_(c["c"])) <= 6000
        pub = serialization.load_der_public_key(oct_(c["pub"]))
        assert isinstance(pub, rsa.RSAPublicKey) and pub.key_size == 3072
    except Exception: sys.exit("Coffre invalide, rien n'est changé.")
    c["k"] = b64(pub.encrypt(cle_donnees(), padding.OAEP(padding.MGF1(hashes.SHA256()), hashes.SHA256(), None)))
    return c

if __name__ == "__main__":
    if sys.argv[1:] == ["ouvre"]: ouvre()
    elif sys.argv[1:] == ["ferme"]: ferme()
    elif sys.argv[1:] == ["acces"]:
        r = acces(os.environ.get("COFFRE", ""))
        with open("acces.json", "w", encoding="utf-8") as h: json.dump(r, h)
    else: sys.exit(__doc__)
