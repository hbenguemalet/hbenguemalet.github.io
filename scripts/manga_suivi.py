#!/usr/bin/env python3
"""Suivi des nouveaux chapitres (MangaDex) -> notification ntfy.

Les titres suivis sont ceux de la liste SEED de manga/index.html dont le statut est « reading » (En cours).
Etat conservé dans manga/suivi.json (dernier chapitre connu par titre). Au premier passage d'un titre,
on enregistre simplement le dernier chapitre existant, sans notifier.

Variables d'environnement :
  NTFY_TOPIC   nom (secret) du canal ntfy ; sans lui, rien n'est envoyé (affichage seulement)
  MD_API / NTFY_URL   surcharges pour les tests
  TEST_NOTIF=1   envoie une notification de test
"""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "manga", "index.html")
STATE = os.path.join(ROOT, "manga", "suivi.json")
API = os.environ.get("MD_API", "https://api.mangadex.org")
NTFY = os.environ.get("NTFY_URL", "https://ntfy.sh")
TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
LANGS = ["en", "fr"]            # langues dans lesquelles un chapitre compte comme « sorti »
RATING = ["safe", "suggestive", "erotica", "pornographic"]
UA = "manga-suivi-bot/1.0"


def nz(t):
    return re.sub(r"[^a-z0-9]", "", str(t).lower())


def get(path, params):
    q = urllib.parse.urlencode(params, doseq=True)
    req = urllib.request.Request(f"{API}{path}?{q}", headers={"User-Agent": UA})
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(3 * (attempt + 1)); continue
            raise
    raise RuntimeError("trop de requêtes (429)")


def watched():
    html = open(PAGE, encoding="utf-8").read()
    m = re.search(r"^const SEED=(\[.*\]);\s*$", html, re.M)
    seed = json.loads(m.group(1))
    return [x[1] for x in seed if x[0] == "reading"]


def nzx(t):
    """comme nz, mais « Hunter x Hunter » == « Hunter × Hunter » == « Hunter Hunter » et sans « the »"""
    t = re.sub(r"\s[x×]\s", " ", str(t).lower())
    return nz(re.sub(r"^the\s+", "", t))


def resolve(title):
    n, nx = nz(title), nzx(title)
    r = get("/manga", {"title": title, "limit": 10, "contentRating[]": RATING})
    cands = []
    for c in r["data"]:
        a = c["attributes"]
        if any(re.search(r"colou?red", t, re.I) for t in a["title"].values()):
            continue
        names = list(a["title"].values()) + [v for o in a.get("altTitles", []) for v in o.values()]
        cands.append((c["id"], a["title"].get("en") or next(iter(a["title"].values())), names))
    for cid, name, names in cands:                       # 1) titre identique
        if any(nz(t) == n or nzx(t) == nx for t in names):
            return cid, name
    if len(nx) >= 10:                                    # 2) titre qui commence pareil (sous-titre en plus)
        for cid, name, names in cands:
            if any(nzx(t).startswith(nx) or nx.startswith(nzx(t)) and len(nzx(t)) >= 10 for t in names):
                return cid, name
    return None, None


def latest(md_id):
    r = get(f"/manga/{md_id}/feed", {"limit": 30, "order[publishAt]": "desc", "translatedLanguage[]": LANGS,
                                      "contentRating[]": RATING})
    now = datetime.now(timezone.utc)
    best = None
    for c in r["data"]:
        a = c["attributes"]
        try:
            if datetime.fromisoformat(a["publishAt"]) > now:
                continue
            ch = float(a["chapter"])
        except (TypeError, ValueError, KeyError):
            continue
        if best is None or ch > best:
            best = ch
    return best


def fmt(x):
    return str(int(x)) if x == int(x) else str(x)


def notify(title, message, click=None):
    if not TOPIC:
        print(f"[ntfy désactivé : pas de NTFY_TOPIC] {title} — {message}")
        return
    body = {"topic": TOPIC, "title": title, "message": message, "tags": ["books"]}
    if click:
        body["click"] = click
    req = urllib.request.Request(NTFY + "/", data=json.dumps(body).encode(), method="POST",
                                 headers={"Content-Type": "application/json", "User-Agent": UA})
    urllib.request.urlopen(req, timeout=30).read()


def main():
    if os.environ.get("TEST_NOTIF") == "1":
        notify("Mangas : test", "Les notifications de nouveaux chapitres fonctionnent ✅")
    try:
        state = json.load(open(STATE, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        state = {"series": {}}
    series = state["series"]
    titles = watched()
    print(f"{len(titles)} titres suivis")
    ok = fail = 0
    unresolved_new = []
    for t in titles:
        try:
            s = series.setdefault(t, {})
            if not s.get("mdId"):
                if s.get("unresolved") and time.time() - s["unresolved"] < 6 * 3600:
                    continue
                md_id, name = resolve(t)
                time.sleep(0.3)
                if not md_id:
                    if not s.get("unresolved"):
                        unresolved_new.append(t)
                    s["unresolved"] = int(time.time()); fail += 1
                    print(f"  ? introuvable sur MangaDex : {t}")
                    continue
                s.pop("unresolved", None); s["mdId"] = md_id; s["name"] = name
            ch = latest(s["mdId"]); time.sleep(0.3); ok += 1
            if ch is None:
                print(f"  - {t} : aucun chapitre publié ({'/'.join(LANGS)})"); continue
            prev = s.get("last")
            if prev is None:
                s["last"] = ch
                print(f"  = {t} : base enregistrée au chapitre {fmt(ch)}")
            elif ch > prev:
                n_new = ch - prev
                msg = f"Chapitre {fmt(ch)}" + (f" (+{fmt(n_new)} depuis le dernier)" if n_new >= 2 else "")
                print(f"  ! {t} : {msg}")
                notify(s.get("name", t), msg, f"https://mangadex.org/title/{s['mdId']}")
                s["last"] = ch
            else:
                print(f"  . {t} : rien de nouveau (chapitre {fmt(ch)})")
            s["checked"] = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")
        except Exception as e:                      # un titre en échec ne bloque pas les autres
            fail += 1
            print(f"  x {t} : {type(e).__name__}: {e}")
    if unresolved_new:
        notify("Mangas : titres introuvables", "Suivi impossible pour : " + " ; ".join(unresolved_new))
    for t in list(series):                           # on oublie ce qui n'est plus « En cours »
        if t not in titles:
            del series[t]
    json.dump(state, open(STATE, "w", encoding="utf-8"), ensure_ascii=False, indent=1, sort_keys=True)
    open(STATE, "a").write("\n")
    print(f"terminé : {ok} vérifiés, {fail} en échec")
    if ok == 0 and titles:
        sys.exit(1)                                  # MangaDex injoignable : le workflow passe au rouge


if __name__ == "__main__":
    main()
