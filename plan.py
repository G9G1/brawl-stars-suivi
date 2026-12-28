"""Choisit l'étape en cours et les suivantes selon le classement du jour, le stuff et les parties jouées."""
import json, math, os, re

SORTIE, CLASS = "data/plan.json", "data/classement.json"
MODES = {"knockout": "Hors-jeu", "bounty": "Prime", "brawlball": "Brawlball", "gemgrab": "Razzia de gemmes", "heist": "Braquage",
         "hotzone": "Zone réservée", "soloshowdown": "Survivant solo", "duoshowdown": "Survivant duo", "trioshowdown": "Survivant trio"}
BUTS = [1000, 1250, 1500, 1750, 2000, 2500, 3000]
DEPART = {"actif": None, "faits": [], "pause": {}}
SUITE, JOURS = 9, 60
PIECES = [0, 0, 20, 55, 130, 270, 560, 1040, 1840, 3090, 4965, 7765]  # prix total pour atteindre chaque niveau
ATTENTE = 14 * 86400

def cle(s): return re.sub(r"[^a-z0-9]", "", s.lower())

def gagne(p):
    """True, False, ou None pour un match nul."""
    if p[4] in ("V", "D", "N"): return {"V": True, "D": False, "N": None}[p[4]]
    if p[5]: return p[5] > 0
    return p[4] <= (4 if "solo" in p[1].lower() else 2)

def bilan(P):
    g = [x for x in map(gagne, P) if x is not None]
    return sum(g), len(g)

def forces(modes):
    F, M = {}, {}
    for m in MODES:
        for c in modes.get(m, []):
            for i, (b, _) in enumerate(c[4]):
                v = (10 - i) / len(modes[m]); F[b] = F.get(b, 0) + v
                M.setdefault(b, {}); M[b][m] = M[b].get(m, 0) + v
    return F, M

def classees(modes):
    """Pour chaque brawler : sur combien de cartes du classé (3 contre 3) il est dans les 10 meilleurs."""
    N, total = {}, 0
    for m in list(MODES)[:6]:
        for c in modes.get(m, []):
            if c[2] != "R": continue
            total += 1
            for b, _ in c[4][:10]: N[b] = N.get(b, 0) + 1
    return N, total

def but(b):
    """Toujours 1 000 d'abord ; au-delà, le palier suivant."""
    h = max(b[1], b[2])
    return 1000 if h < 1000 else next((x for x in BUTS if x > h + 30), None)

def pret(b):
    """Niveau 9, un gadget et un pouvoir star : rien à acheter pour aller à 1 000."""
    return b[0] >= 9 and bool(b[3]) and bool(b[4])

def calcul(brawlers, jouees, modes, t):
    F, M = forces(modes); rang = {b: i + 1 for i, b in enumerate(sorted(F, key=F.get, reverse=True))}
    N, total = classees(modes)
    recent = [p for p in jouees if t - p[0] < JOURS * 86400 and p[3] not in ("friendly", "training")]
    L = {}
    for n, b in brawlers.items():
        k, h, nv, g = cle(n), max(b[1], b[2]), b[0], but(b)
        if not g: continue
        mes = [p for p in recent if p[6] == n]; v, tot = bilan(mes)
        moi = min(1.5, max(.5, (v + 3) / (tot + 6) / .5))
        s = math.sqrt(F.get(k, 0) + 1) * moi
        s *= 1.15 if nv >= 11 else 1.07 if nv == 10 else 1 if nv == 9 else .7 if nv == 8 else .5 if nv == 7 else .2
        s *= .8 + (.1 if b[3] else 0) + (.15 if b[4] else 0)
        s *= 1.3 if h < 300 else 1.2 if h < 500 else 1 if h < 750 else .7 if h < 1000 else .3
        # Utile en classé (au moins une carte sur cinq) : il passe avant les autres, rangé par nombre de cartes.
        nb = N.get(k, 0); utile = total > 0 and nb >= total / 5
        if utile: s = 1000 + nb * min(1.2, max(.8, moi)) * (1.1 if nv >= 11 else 1 if nv >= 8 else .95 if nv == 7 else .85 if nv == 6 else .7)
        mm = dict(M.get(k, {}))
        for m in MODES:
            q = [p for p in mes if cle(p[1]) == m]; a, c = bilan(q)
            if c >= 4: mm[m] = (mm.get(m, 0) + 1) * min(1.6, max(.4, a / c / .5))
        o = sorted(mm, key=mm.get, reverse=True) + ["brawlball", "gemgrab"]; o = list(dict.fromkeys(o))[:2]
        r = [f"utile sur {nb} des {total} cartes du classé"] if utile else []
        if tot >= 8: r.append(f"tu gagnes {round(v / tot * 10)} parties sur 10 avec")
        if rang.get(k, 99) <= 40: r.append(f"{'le' if rang[k] == 1 else str(rang[k]) + 'e'} plus fort en ce moment")
        if h < 350: r.append("peu de trophées, donc montée facile")
        elif nv >= 10: r.append(f"déjà niveau {nv} chez toi")
        if nv < 9: r.append("à monter au niveau 9 pour aller jusqu’au bout")
        if pret(b) and h < 1000: r = ["rien à acheter, il est prêt"] + r
        r = ", ".join(r[:2 if utile else 3]) or "bon choix avec ce que tu as"
        L[n] = [s, [n, b[1], g, MODES[o[0]], MODES[o[1]], r[0].upper() + r[1:]]]
    return L

def equipe(brawlers, modes, L, D, t):
    """Les 12 brawlers à avoir niveau 11 pour le classé. D = {nom: [niveau au moment du choix, faible depuis]}.
    La liste est stable : on n'enlève jamais un brawler déjà monté depuis son choix, ni un niveau 11."""
    N, total = classees(modes)
    if not total: return D
    K = [[b for b, _ in c[4][:10]] for m in list(MODES)[:6] for c in modes.get(m, []) if c[2] == "R"]
    nb, pret = lambda n: N.get(cle(n), 0), lambda n: brawlers[n][0] >= 11
    G = {}
    for n, (nv, depuis) in D.items():
        if n not in brawlers: continue
        depuis = 0 if nb(n) >= max(2, total / 12) else depuis or t
        if depuis and t - depuis > ATTENTE and not pret(n) and brawlers[n][0] <= nv: continue
        G[n] = [nv, depuis]
    ordre = lambda n: -L[n][0] if n in L else 0
    # Un niveau 11 déjà utile ne coûte rien : il entre toujours, à la place du dernier pas encore commencé.
    for n in sorted((n for n in brawlers if pret(n) and n not in G and nb(n) >= total / 8), key=lambda n: -nb(n)):
        if len(G) >= 12:
            libres = [q for q in G if not pret(q) and brawlers[q][0] <= G[q][0]]
            if not libres: break
            del G[max(libres, key=ordre)]
        G[n] = [11, 0]
    def couvre(E):
        s = 0
        for c in K:
            i = [10 - i for i, b in enumerate(c) if b in E][:3]
            s += sum(a * p for a, p in zip(i, (1, .6, .35)))
        return s
    while len(G) < 12:
        E = {cle(n) for n in G}; avant = couvre(E)
        V = [((couvre(E | {cle(n)}) - avant) / (1 + (PIECES[11] - PIECES[min(11, brawlers[n][0])]) / 3500), nb(n), n) for n in brawlers if n not in G]
        if not V or max(V)[0] <= 0: break
        n = max(V)[2]; G[n] = [brawlers[n][0], 0]
    return dict(sorted(G.items(), key=lambda q: (not pret(q[0]), -nb(q[0]) if pret(q[0]) else ordre(q[0]))))

def actualiser(brawlers, jouees, t):
    try:
        with open(SORTIE, encoding="utf-8") as f: E = json.load(f)
    except (OSError, ValueError): E = json.loads(json.dumps(DEPART))
    with open(CLASS, encoding="utf-8") as f: modes = json.load(f)["modes"]
    if not modes: raise ValueError("classement vide")
    L = calcul(brawlers, jouees, modes, t); E["pause"] = {}
    if E["actif"]: E["actif"][2] = max(1000, E["actif"][2])
    # Objectif au-delà de 1 000 : seulement quand il ne reste rien d'autre à monter.
    # Avant : d'abord ceux qui ne coûtent rien, puis les autres ; dans chaque groupe, les plus utiles en classé devant.
    ordre = lambda sauf: [n for n in sorted(L, key=lambda n: (L[n][1][2] > 1000, not pret(brawlers[n]), -L[n][0])) if n not in sauf]
    for _ in range(5):
        a = E["actif"]
        if a and a[0] in brawlers:
            # Un brawler commencé reste l'étape en cours jusqu'à son objectif, même après des défaites.
            if max(brawlers[a[0]][1], brawlers[a[0]][2]) >= a[2]: E["faits"].append([a[0], a[1], a[2], t]); a = None
        else: a = None
        if a: break
        o = ordre([]); E["actif"] = [o[0], brawlers[o[0]][1], L[o[0]][1][2], t] if o else None
        if not o: break
    # Une seule étape finie par brawler : anciens objectifs 500 et 750 regroupés en 1 000.
    F = {}
    for n, d, b, h in E["faits"]:
        b = max(1000, b)
        if n in brawlers and max(brawlers[n][1], brawlers[n][2]) >= b: F[n] = [n, F.pop(n)[1] if n in F else d, b, h]
    E["faits"] = list(F.values()); a = E["actif"]
    try: E["douze"] = equipe(brawlers, modes, L, E.get("douze") or {}, t)
    except Exception as x: print("Équipe non calculée :", type(x).__name__, x)
    with open(SORTIE, "w", encoding="utf-8") as f: json.dump(E, f, ensure_ascii=False)
    ligne = lambda n: L[n][1]
    act = None
    if a: act = [a[0], a[1], a[2], *(ligne(a[0])[3:] if a[0] in L else ["Brawlball", "Razzia de gemmes", "En cours"])]
    return {"faits": [[n, d, b, "Brawlball", "Hors-jeu", "Étape finie"] for n, d, b, _ in E["faits"][-20:]], "actif": act,
            "suite": [ligne(n) for n in ordre([a[0]] if a else [])[:max(5, SUITE - len(E["faits"]))]], "pause": list(E["pause"]), "douze": list(E.get("douze") or {}),
            # Les prochains à équiper, pour savoir où mettre ses pièces quand toute la route est déjà prête.
            "apres": [n for n in ordre([a[0]] if a else []) if L[n][1][2] <= 1000 and not pret(brawlers[n])][:5]}
