#!/usr/bin/env python3
"""Suivi des nouveaux chapitres (MangaDex + MangaUpdates) -> notification ntfy.

Titres suivis : ceux de la liste SEED de manga/index.html dont le statut est « reading » (En cours).
Sources :  MangaDex (chapitres publiés en en/fr)  et  MangaUpdates (agrégateur des sorties des groupes de scan :
Asura, Vortex, etc.). Chaque source garde son propre « dernier chapitre » ; un chapitre n'est notifié qu'une fois,
même si les deux sources le voient.

État : manga/suivi.json. Corrections manuelles d'identifiants : manga/suivi-ids.json
  {"Titre": {"md": "<uuid MangaDex>", "mu": <id MangaUpdates>}}

Variables : NTFY_TOPIC (secret), MD_API / MU_API / NTFY_URL (tests), TEST_NOTIF=1 (notification de test)
"""
import json, os, re, sys, time, urllib.parse, urllib.request, urllib.error
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAGE = os.path.join(ROOT, "manga", "index.html")
STATE = os.path.join(ROOT, "manga", "suivi.json")
ALIAS = os.path.join(ROOT, "manga", "suivi-ids.json")
LISTE = os.path.join(ROOT, "manga", "suivi-liste.json")  # liste à surveiller, prioritaire sur SEED
MD = os.environ.get("MD_API", "https://api.mangadex.org")
MU = os.environ.get("MU_API", "https://api.mangaupdates.com/v1")
NTFY = os.environ.get("NTFY_URL", "https://ntfy.sh")
TOPIC = os.environ.get("NTFY_TOPIC", "").strip()
LANGS = ["en", "fr"]
RATING = ["safe", "suggestive", "erotica", "pornographic"]
UA = "manga-suivi-bot/1.0"


def nz(t):
    return re.sub(r"[^a-z0-9]", "", str(t).lower())


def nzx(t):
    """« Hunter x Hunter » == « Hunter × Hunter » == « Hunter Hunter » ; sans « the » initial"""
    t = re.sub(r"\s[x×]\s", " ", str(t).lower())
    return nz(re.sub(r"^the\s+", "", t))


def http(url, data=None, method=None):
    for attempt in range(4):
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"User-Agent": UA, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429:
                time.sleep(3 * (attempt + 1)); continue
            raise
    raise RuntimeError("trop de requêtes (429)")


def md_get(path, params):
    return http(f"{MD}{path}?{urllib.parse.urlencode(params, doseq=True)}")


def matches(title, names):
    n, nx = nz(title), nzx(title)
    if any(nz(t) == n or nzx(t) == nx for t in names):
        return True
    return len(nx) >= 10 and any(nzx(t).startswith(nx) or (nx.startswith(nzx(t)) and len(nzx(t)) >= 10) for t in names)


# ---------------- MangaDex ----------------
def md_resolve(title):
    r = md_get("/manga", {"title": title, "limit": 10, "contentRating[]": RATING})
    cands = []
    for c in r["data"]:
        a = c["attributes"]
        if any(re.search(r"colou?red", t, re.I) for t in a["title"].values()):
            continue
        names = list(a["title"].values()) + [v for o in a.get("altTitles", []) for v in o.values()]
        cands.append((c["id"], a["title"].get("en") or next(iter(a["title"].values())), names))
    n, nx = nz(title), nzx(title)
    for cid, name, names in cands:                       # titre identique d'abord
        if any(nz(t) == n or nzx(t) == nx for t in names):
            return cid, name
    for cid, name, names in cands:
        if matches(title, names):
            return cid, name
    return None, None


def md_latest(md_id):
    r = md_get(f"/manga/{md_id}/feed", {"limit": 30, "order[publishAt]": "desc", "translatedLanguage[]": LANGS,
                                         "contentRating[]": RATING})
    now, best = datetime.now(timezone.utc), None
    for c in r["data"]:
        a = c["attributes"]
        try:
            if datetime.fromisoformat(a["publishAt"]) > now:
                continue
            ch = float(a["chapter"])
        except (TypeError, ValueError, KeyError):
            continue
        best = ch if best is None or ch > best else best
    return best


# ---------------- MangaUpdates ----------------
def mu_detail(mu_id):
    return http(f"{MU}/series/{mu_id}")


def mu_names(d):
    return [d.get("title")] + [a.get("title") for a in d.get("associated", [])]


def mu_resolve(title):
    r = http(f"{MU}/series/search", json.dumps({"search": title, "stype": "title", "perpage": 6}).encode(), "POST")
    for x in r.get("results", [])[:4]:
        d = mu_detail(x["record"]["series_id"]); time.sleep(0.3)
        if matches(title, [n for n in mu_names(d) if n]):
            return d["series_id"], d
    return None, None


def mu_latest(d):
    v = d.get("latest_chapter")
    try:
        return float(v) if v is not None else None
    except (TypeError, ValueError):
        return None


# ---------------- ntfy ----------------
def notify(title, message, click=None):
    if not TOPIC:
        print(f"[ntfy désactivé : pas de NTFY_TOPIC] {title} — {message}")
        return
    body = {"topic": TOPIC, "title": title, "message": message, "tags": ["books"]}
    if click:
        body["click"] = click
    http(NTFY + "/", json.dumps(body).encode(), "POST")


def fmt(x):
    return str(int(x)) if x == int(x) else str(x)


def watched():
    """Titres à surveiller : manga/suivi-liste.json s'il existe, sinon les « reading » du SEED."""
    if os.path.exists(LISTE):
        try:
            with open(LISTE, encoding="utf-8") as f:
                l = json.load(f)
            titles = [t.strip() for t in (l.get("titres", l) if isinstance(l, dict) else l) if isinstance(t, str) and t.strip()]
            if titles:
                return titles
        except (ValueError, OSError) as e:
            print(f"suivi-liste.json illisible ({e}), retour au SEED", file=sys.stderr)
    html = open(PAGE, encoding="utf-8").read()
    seed = json.loads(re.search(r"^const SEED=(\[.*\]);\s*$", html, re.M).group(1))
    return [x[1] for x in seed if x[0] == "reading"]


def migrate(s):
    """ancien format {mdId,last,...} -> {md:{id,last}}"""
    if "mdId" in s and "md" not in s:
        s["md"] = {"id": s.pop("mdId"), "last": s.pop("last", None)}
    s.pop("checked", None)
    s.pop("unresolved", None)
    return s


def check_source(label, s, title, aliases, resolve, latest, url_of):
    """-> (chapitre, url) du dernier chapitre vu si NOUVEAU pour cette source, sinon None. Lève si échec réseau."""
    src = s.setdefault(label, {})
    if aliases.get(label) and src.get("id") != aliases[label]:
        src["id"] = aliases[label]
    detail = None
    if not src.get("id"):
        if src.get("miss") and time.time() - src["miss"] < 6 * 3600:
            return "skip", None
        res = resolve(title); time.sleep(0.3)
        if not res[0]:
            src["miss"] = int(time.time())
            print(f"  ? {title} : introuvable sur {label}")
            return "miss", None
        src.pop("miss", None); src["id"] = res[0]
        if res[1] is not None and label == "md":
            s.setdefault("name", res[1])
        detail = res[1] if label == "mu" else None
    ch = latest(src["id"], detail); time.sleep(0.3)
    if ch is None:
        print(f"  - {title} [{label}] : aucun chapitre trouvé")
        return "ok", None
    prev = src.get("last")
    src["last"] = ch
    if prev is None:
        print(f"  = {title} [{label}] : base au chapitre {fmt(ch)}")
        return "ok", None
    if ch > prev:
        print(f"  ! {title} [{label}] : {fmt(prev)} -> {fmt(ch)}")
        return "ok", (ch, url_of(src), ch - prev)
    print(f"  . {title} [{label}] : rien de nouveau ({fmt(ch)})")
    return "ok", None


def main():
    if os.environ.get("TEST_NOTIF") == "1":
        notify("Mangas : test", "Les notifications de nouveaux chapitres fonctionnent ✅")
    try:
        state = json.load(open(STATE, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        state = {"series": {}}
    try:
        aliases_all = json.load(open(ALIAS, encoding="utf-8"))
    except (FileNotFoundError, ValueError):
        aliases_all = {}
    series, titles = state["series"], watched()
    print(f"{len(titles)} titres suivis")
    ok = fail = 0
    nowhere = []
    for t in titles:
        s = migrate(series.setdefault(t, {}))
        al = aliases_all.get(t, {})
        events, found = [], False

        def md_lat(i, d): return md_latest(i)
        def mu_lat(i, d):
            d = d or mu_detail(i)
            if d.get("title") and not s.get("name"):
                s["name"] = d["title"]
            if d.get("url"):
                s["mu"]["url"] = d["url"]
            return mu_latest(d)
        for label, resolve, latest, url_of in (
            ("md", md_resolve, md_lat, lambda src: f"https://mangadex.org/title/{src['id']}"),
            ("mu", mu_resolve, mu_lat, lambda src: src.get("url") or f"https://www.mangaupdates.com/series/{src['id']}"),
        ):
            try:
                status, ev = check_source(label, s, t, al, resolve, latest, url_of)
            except Exception as e:
                fail += 1
                print(f"  x {t} [{label}] : {type(e).__name__}: {e}")
                if s.get(label, {}).get("id"):
                    found = True
                continue
            if status == "ok":
                ok += 1; found = True
            elif status == "skip":
                found = found or bool(s.get(label, {}).get("id"))
            if ev:
                events.append(ev)
            if s.get(label, {}).get("id"):
                found = True
        if events:
            done = s.setdefault("notified", [])
            ch, url, gap = max(events)
            if ch not in done:                           # déjà notifié (vu par l'autre source) ? on se tait
                msg = f"Chapitre {fmt(ch)}" + (f" (+{fmt(gap)})" if gap >= 2 else "")
                notify(s.get("name", t), msg, url)
            s["notified"] = sorted(set(done) | {e[0] for e in events})[-20:]
        if not found:
            nowhere.append(t)
    if nowhere:
        new = [t for t in nowhere if not series[t].get("warned")]
        for t in nowhere:
            series[t]["warned"] = True
        if new:
            notify("Mangas : titres introuvables", "Suivi impossible pour : " + " ; ".join(new))
    for t in list(series):
        if t not in titles:
            del series[t]
        elif t not in nowhere:
            series[t].pop("warned", None)
    state["updated"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    with open(STATE, "w", encoding="utf-8") as f:
        json.dump(state, f, ensure_ascii=False, indent=1, sort_keys=True); f.write("\n")
    print(f"terminé : {ok} vérifications réussies, {fail} échecs")
    if ok == 0 and titles:
        sys.exit(1)


if __name__ == "__main__":
    main()
