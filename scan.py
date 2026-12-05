#!/usr/bin/env python3
"""Scanne les résultats de recherche Geneanet et classe les fiches les plus probables.
Usage: python3 scan.py arbre.ged -o rapport.html [--min 40] [--limit 50] [--delay 4] [--fake candidats.json]
"""
import argparse, html, json, re, sys, time, unicodedata, urllib.parse
from difflib import SequenceMatcher

# ---------- GEDCOM ----------
def parse_ged(path):
    raw = open(path, 'rb').read()
    try: text = raw.decode('utf-8-sig')
    except UnicodeDecodeError: text = raw.decode('cp1252')
    indis, fams, cur, ctx, sub = {}, {}, None, None, None
    for line in text.splitlines():
        m = re.match(r'^\s*(\d+)\s+(?:(@[^@]+@)\s+)?(\w+)\s?(.*)$', line)
        if not m: continue
        lvl, xid, tag, val = int(m[1]), m[2], m[3], m[4].strip()
        if lvl == 0:
            cur = sub = None
            if tag == 'INDI': cur = indis[xid] = dict(id=xid, name='', famc=[], fams=[], ev={}); ctx = 'I'
            elif tag == 'FAM': cur = fams[xid] = dict(id=xid, husb=None, wife=None, chil=[], ev={}); ctx = 'F'
            continue
        if cur is None: continue
        if lvl == 1:
            sub = None
            if ctx == 'I':
                if tag == 'NAME' and not cur['name']: cur['name'] = val
                elif tag == 'FAMC': cur['famc'].append(val)
                elif tag == 'FAMS': cur['fams'].append(val)
                elif tag in ('BIRT', 'CHR', 'DEAT', 'BURI'): sub = tag; cur['ev'].setdefault(tag, {})
            else:
                if tag == 'HUSB': cur['husb'] = val
                elif tag == 'WIFE': cur['wife'] = val
                elif tag == 'CHIL': cur['chil'].append(val)
                elif tag == 'MARR': sub = tag; cur['ev'].setdefault(tag, {})
        elif lvl == 2 and sub and tag in ('DATE', 'PLAC'):
            cur['ev'][sub][tag.lower()] = val
    return indis, fams

def split_name(n):
    m = re.match(r'^(.*?)\s*/(.*?)/', n or '')
    return (m[1].strip(), m[2].strip()) if m else ((n or '').strip(), '')

def year(d):
    m = re.search(r'\b(\d{4})\b', d or ''); return int(m[1]) if m else None

def profile(indis, fams, p):
    g, s = split_name(p['name'])
    ev = p['ev']; birth = ev.get('BIRT') or ev.get('CHR') or {}
    f = m = sp = None
    if p['famc'] and p['famc'][0] in fams:
        fam = fams[p['famc'][0]]
        f = split_name(indis[fam['husb']]['name']) if fam['husb'] in indis else None
        m = split_name(indis[fam['wife']]['name']) if fam['wife'] in indis else None
    spouses = []
    for fid in p['fams']:
        fam = fams.get(fid)
        if not fam: continue
        sid = fam['husb'] if fam['wife'] == p['id'] else fam['wife']
        if sid in indis: spouses.append(split_name(indis[sid]['name']))
    return dict(id=p['id'], given=g, sur=s, by=year(birth.get('date')), bp=birth.get('plac', ''),
                dy=year((ev.get('DEAT') or {}).get('date')), dp=(ev.get('DEAT') or {}).get('plac', ''),
                father=f, mother=m, spouses=spouses)

# ---------- score ----------
def norm(s):
    s = unicodedata.normalize('NFKD', s or '').encode('ascii', 'ignore').decode().lower()
    return re.sub(r'[^a-z ]', ' ', s).split()

def sim(a, b):
    a, b = ' '.join(norm(a)), ' '.join(norm(b))
    return SequenceMatcher(None, a, b).ratio() if a and b else 0.0

def year_pts(mine, theirs, w, tol=2):
    if mine is None or theirs is None: return None
    d = abs(mine - theirs)
    return w if d == 0 else w * 0.7 if d <= tol else w * 0.3 if d <= 5 else -w * 0.5

def place_pts(mine, theirs, w):
    if not mine or not theirs: return None
    return w * (1 if sim(mine.split(',')[0], theirs.split(',')[0]) > 0.8 else -0.3)

def person_pts(mine, theirs, w):
    if not mine or not theirs: return None
    g = sim(mine[0].split(' ')[0], theirs[0].split(' ')[0]); s = sim(mine[1], theirs[1])
    return w if (g > .8 and s > .8) else w * 0.4 if g > .8 or s > .8 else -w * 0.3

def score(me, c):
    """Score 0-100 ; les critères absents d'un côté sont ignorés (pas de pénalité)."""
    parts, why = [], []
    def add(name, pts, w):
        if pts is not None: parts.append((pts, w)); why.append(('✓' if pts > 0 else '✗') + ' ' + name)
    add('nom', (sim(me['sur'], c.get('sur', '')) * 20 if sim(me['sur'], c.get('sur', '')) > .75 else -20), 20)
    add('prénom', (sim(me['given'].split(' ')[0], c.get('given', '').split(' ')[0]) * 15 - 3), 15)
    add('année naissance', year_pts(me['by'], c.get('by'), 20), 20)
    add('lieu naissance', place_pts(me['bp'], c.get('bp'), 10), 10)
    add('année décès', year_pts(me['dy'], c.get('dy'), 5), 5)
    add('père', person_pts(me['father'], c.get('father'), 10), 10)
    add('mère', person_pts(me['mother'], c.get('mother'), 10), 10)
    sp = None
    if me['spouses'] and c.get('spouse'):
        sp = max(person_pts(x, tuple(c['spouse']), 10) for x in me['spouses'])
    add('conjoint', sp, 10)
    if not parts: return 0, why
    got = sum(max(p, 0) for p, _ in parts); mx = sum(w for _, w in parts)
    neg = sum(min(p, 0) for p, _ in parts)
    return max(0, min(100, round(100 * (got + neg) / mx))), why

# ---------- recherche ----------
def search_url(me, tol=5):
    q = {'go': '1', 'nom': me['sur'], 'prenom': me['given'].split(' ')[0], 'size': '20'}
    if me['by']: q.update(type_periode='between', **{'from': me['by'] - tol, 'to': me['by'] + tol})
    pl = me['bp'] or me['dp']
    if pl: q['place__0__'] = pl.split(',')[0].strip()
    return 'https://www.geneanet.org/fonds/individus/?' + urllib.parse.urlencode(q)

def get_candidates(me, fake=None):
    """Retourne une liste de dicts: given, sur, by, dy, bp, dp, father(prénom,nom), mother, spouse, url.
    À brancher sur le client de geneanet_export (search_persons / get_person) : voir searcher.py."""
    if fake is not None: return fake.get(me['id'], [])
    try:
        import searcher
    except ImportError:
        sys.exit("searcher.py introuvable : branchez le client Geneanet (voir README) ou utilisez --fake.")
    return searcher.search(me)

# ---------- rapport ----------
def report(results, path):
    h = ['<meta charset="utf-8"><title>Rapport</title><style>body{font:15px system-ui;max-width:900px;margin:auto;padding:12px}'
         'li{margin:4px 0}.s{font-weight:700}.mut{color:#777}</style><h1>Candidats Geneanet</h1>']
    for me, top in results:
        h.append(f"<h3>{html.escape(me['given'])} {html.escape(me['sur'])} <span class=mut>({me['by'] or '?'})</span></h3>"
                 f"<a href='{html.escape(search_url(me))}'>Ouvrir la recherche</a><ul>")
        if not top: h.append('<li class=mut>Aucun candidat au-dessus du seuil.</li>')
        for sc, why, c in top:
            nm = html.escape(f"{c.get('given','')} {c.get('sur','')} ({c.get('by') or '?'})")
            h.append(f"<li><span class=s>{sc}/100</span> <a href='{html.escape(c.get('url','#'))}'>{nm}</a>"
                     f"<br><span class=mut>{html.escape(' · '.join(why))}</span></li>")
        h.append('</ul>')
    open(path, 'w', encoding='utf-8').write('\n'.join(h))
    data = {me['id']: [dict(score=sc, why=why, given=c.get('given', ''), sur=c.get('sur', ''), by=c.get('by'),
                            url=c.get('url', '')) for sc, why, c in top] for me, top in results}
    open(re.sub(r'\.html?$', '', path) + '.json', 'w', encoding='utf-8').write(json.dumps(data, ensure_ascii=False))

def main():
    ap = argparse.ArgumentParser(); ap.add_argument('ged'); ap.add_argument('-o', default='rapport.html')
    ap.add_argument('--min', type=int, default=40); ap.add_argument('--limit', type=int, default=50)
    ap.add_argument('--delay', type=float, default=4.0); ap.add_argument('--fake')
    a = ap.parse_args()
    indis, fams = parse_ged(a.ged)
    fake = json.load(open(a.fake)) if a.fake else None
    targets = [profile(indis, fams, p) for p in indis.values()]
    targets = [t for t in targets if t['sur'] and (not t['father'] or not t['mother'] or t['dy'] is None)][:a.limit]
    out = []
    for i, me in enumerate(targets):
        cands = get_candidates(me, fake)
        ranked = sorted(((*score(me, c), c) for c in cands), key=lambda x: -x[0])
        out.append((me, [r for r in ranked if r[0] >= a.min][:3]))
        if not fake and i < len(targets) - 1: time.sleep(a.delay)
    report(out, a.o); print(f'{len(out)} personnes traitées → {a.o}')

if __name__ == '__main__': main()
