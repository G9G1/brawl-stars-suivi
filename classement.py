"""Lit une fois par jour la page publique des cartes de SeeMeta et écrit data/classement.json.
Si la lecture échoue ou paraît bizarre, l'ancien classement est gardé."""
import html, json, os, re, time, urllib.request

PAGE = "https://seemeta.com/fr/brawl-stars/maps"
NUMEROS = "https://api.brawlapi.com/v1/maps"  # numéro de chaque carte, pour trouver son image
SORTIE = "data/classement.json"
MODES = ["knockout", "bounty", "brawl-ball", "gem-grab", "heist", "hot-zone", "solo-showdown", "duo-showdown", "trio-showdown",
         "brawl-hockey", "brawl-arena", "brawl-ball-5v5", "basket-brawl", "knockout-5v5", "presentplunder", "present-plunder",
         "wipeout-5v5", "wipeout", "safe-blast", "treasure-hunt", "soul-collector"]
CLASSIQUES = {m.replace("-", "") for m in MODES[:9]}
JOUR, REPRISE, GARDE = 23 * 3600, 3 * 3600, 90 * 86400

def texte(s): return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()
def nombre(s): return int(re.sub(r"\D", "", s) or 0)

def analyser(h):
    """-> {mode: [[carte, nom français, R classé / T trophées, parties, [[brawler, réussite]...]]...]}"""
    res = {}
    for bloc in re.split(r'<details id="map-', h)[1:]:
        ident = bloc[:bloc.index('"')].lower()
        mode = next((m for m in sorted(MODES, key=len, reverse=True) if ident.startswith(m + "-")), None)
        titre = re.search(r"<h3[^>]*>(.*?)</h3>", bloc, re.S)
        table = re.search(r"<table data-map-table.*?</table>", bloc, re.S)
        if not (mode and titre and table): continue
        info = re.search(r"</h3>.*?<span[^>]*>(.*?)</span>", bloc, re.S)
        info = texte(info[1]) if info else ""
        lignes = []
        for l in re.findall(r"<tr>(.*?)</tr>", table[0], re.S):
            b = re.search(r"#brawler-([a-z0-9-]+)", l)
            v = re.search(r"<td[^>]*>\s*(\d+(?:[.,]\d+)?)\s*%", l)
            if b and v: lignes.append([b[1].replace("-", ""), float(v[1].replace(",", "."))])
        if len(lignes) >= 5:
            res.setdefault(mode.replace("-", ""), []).append([ident[len(mode) + 1:].replace("-", " "), texte(titre[1]).replace("'", "’"),
                "R" if "class" in info.lower() else "T", nombre(re.sub(r"^\D*", "", info)), lignes[:10]])
    return res

def valide(res):
    cartes = [c for m in res.values() for c in m]
    return (CLASSIQUES <= set(res) and len(cartes) >= 80 and len({b for c in cartes for b, _ in c[4]}) >= 50
            and all(10 < v < 100 for c in cartes for _, v in c[4]))

def telecharger():
    req = urllib.request.Request(PAGE, headers={"User-Agent": "brawl-stars-suivi (+https://github.com/G9G1/brawl-stars-suivi)"})
    with urllib.request.urlopen(req, timeout=45) as r: return r.read(8_000_000).decode("utf-8", "replace")

def cle(s): return re.sub(r"[^a-z0-9]", "", s.lower())

def sorties(vieux, res, t):
    """Cartes absentes du nouveau classement : gardées 90 jours avec leurs derniers chiffres, [..., heure de lecture]."""
    anc = {}
    for mode in set(vieux["modes"]) | set(vieux.get("anciennes", {})):
        la, T = {cle(c[0]) for c in res.get(mode, [])}, []
        for c in [c[:5] + [vieux["lu"]] for c in vieux["modes"].get(mode, [])] + vieux.get("anciennes", {}).get(mode, []):
            if cle(c[0]) not in la and t - c[5] < GARDE: la.add(cle(c[0])); T.append(c)
        if T: anc[mode] = T
    return anc

def image(i):
    req = urllib.request.Request(f"https://cdn.brawlify.com/maps/regular/{i}.png", method="HEAD", headers={"User-Agent": "Mozilla/5.0 brawl-stars-suivi"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r: return r.status == 200
    except OSError: return False

def numeros(noms, avant):
    """{carte: numéro}. Facultatif : en cas d'échec, les anciens numéros restent."""
    try:
        req = urllib.request.Request(NUMEROS, headers={"User-Agent": "Mozilla/5.0 brawl-stars-suivi"})
        with urllib.request.urlopen(req, timeout=30) as r: L = json.loads(r.read(20_000_000))["list"]
        n = {}
        for m in sorted(L, key=lambda m: (not m.get("disabled"), m["id"])): n[cle(m["name"])] = m["id"]
        n = {**avant, **{k: n[k] for k in noms if k in n}}
        sans = [k for k in sorted(noms & set(n)) if not os.path.exists(f"img/c/{n[k]}.webp") and not image(n[k])]
        print("Cartes sans image :", sans)
        return n
    except Exception as x: print("Numéros des cartes indisponibles :", type(x).__name__); return avant

def actualiser(t=None):
    """Renvoie l'heure du dernier classement correct, ou 0. Ne lève jamais d'erreur."""
    t = int(t or time.time())
    try:
        with open(SORTIE, encoding="utf-8") as f: vieux = json.load(f)
    except (OSError, ValueError): vieux = {"lu": 0, "essai": 0, "modes": {}}
    if (t - vieux["lu"] < JOUR and "ids" in vieux) or t - vieux["essai"] < REPRISE: return vieux["lu"]
    try:
        res = analyser(telecharger())
        if valide(res):
            anc = sorties(vieux, res, t)
            noms = {cle(c[0]) for d in (res, anc) for m in d.values() for c in m}
            vieux = {"lu": t, "essai": t, "modes": res, "anciennes": anc, "ids": numeros(noms, vieux.get("ids", {}))}
            print("Classement relu :", sum(map(len, res.values())), "cartes, gardées :", sum(map(len, anc.values())), ", sans numéro :", sorted(noms - set(vieux["ids"])))
            print("Zone réservée :", [c[0] for c in res["hotzone"]], "gardées :", [c[0] for c in anc.get("hotzone", [])])
        else: vieux["essai"] = t; print("Classement illisible, ancien gardé")
    except Exception as x: vieux["essai"] = t; print("Classement indisponible, ancien gardé :", type(x).__name__)
    os.makedirs("data", exist_ok=True)
    with open(SORTIE, "w", encoding="utf-8") as f: json.dump(vieux, f, ensure_ascii=False, separators=(",", ":"))
    return vieux["lu"]
