"""카드 2단계 자료 만들기 (형 2026-12-25 — 옛 선수 모으기가 중요)
   data/kbo-records.json(1982~2026 KBO 기록실) → data/cards/<구단>.json
   쓰는 법:  python tools/make_cards.py
   카드 = 그 구단(전신 포함)에서 1군에 한 번이라도 뛴 선수 기본판 + 잘한 시즌판 + 구단 레전드 스페셜판.
   시대 = 2020 · 2010 · 2000 · 1990 · 1980 (기본판은 그 구단에서 가장 많이 뛴 해의 시대, 시즌판은 그 해의 시대).
   한 줄 = [id, 이름, 'b'|'p', 별, 시대, 판('base'|'season'|'sp'), 설명]"""
import json, os, re, sys
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(__file__), '..')
D = json.load(open(os.path.join(ROOT, 'data', 'kbo-records.json'), encoding='utf-8'))
FR = {'LG': ['LG', 'MBC'], 'KIA': ['KIA', '해태'], 'DS': ['두산', 'OB'], 'SSG': ['SSG', 'SK'],
      'KW': ['키움', '넥센', '우리', '히어로즈'], 'HH': ['한화', '빙그레'], 'LT': ['롯데'], 'SS': ['삼성'],
      'NC': ['NC'], 'KT': ['KT']}
TEAM2FR = {n: f for f, ns in FR.items() for n in ns}
HC = D['hit']['cols']; PC = D['pit']['cols']
hi = lambda c: HC.index(c); pi = lambda c: PC.index(c)

def num(v):
    s = str(v if v is not None else '').strip()
    if not s: return 0.0
    if '/' in s:
        x = 0.0
        for t in s.split(' '):
            if '/' in t: a, b = t.split('/'); x += float(a) / float(b)
            elif t: x += float(t)
        return x
    try: return float(s.replace(',', ''))
    except ValueError: return 0.0

def era(y): return 2020 if y >= 2020 else (y // 10) * 10

years = sorted(int(y) for y in D['hit'] if y.isdigit())
# 팀 경기 수(그 해 그 팀 타자 최다 경기) — 규정 타석 · 이닝
team_g = defaultdict(int)
for y in years:
    for pid, r in D['hit'][str(y)].items():
        team_g[(y, r[1])] = max(team_g[(y, r[1])], int(num(r[hi('G')])))

out = {f: {} for f in FR}
PIT_KEYS = set(); BAT_PA = defaultdict(float)
for y in years:
    for pid, r in D['hit'].get(str(y), {}).items():
        if r[1] in TEAM2FR: BAT_PA[(TEAM2FR[r[1]], pid)] += num(r[HC.index('PA')])
for y in years:
    for pid, r in D['pit'].get(str(y), {}).items():
        if r[1] in TEAM2FR: PIT_KEYS.add((TEAM2FR[r[1]], pid))
for kind, key in (('b', 'hit'), ('p', 'pit')):
    car = defaultdict(lambda: defaultdict(float))   # (fr,pid) → 누적
    seasons = defaultdict(list)                     # (fr,pid) → [(y, row)]
    names = {}
    for y in years:
        for pid, r in D[key].get(str(y), {}).items():
            fr = TEAM2FR.get(r[1])
            if not fr: continue
            k = (fr, pid); names[k] = r[0]; seasons[k].append((y, r))
            c = car[k]; c['G'] += num(r[(hi if kind == 'b' else pi)('G')])
            if kind == 'b':
                for col in ('PA', 'AB', 'H', 'HR', 'RBI'): c[col] += num(r[hi(col)])
            else:
                for col in ('W', 'L', 'SV', 'HLD', 'IP', 'ER', 'SO'): c[col] += num(r[pi(col)])
    for k, ss in seasons.items():
        fr, pid = k; nm = names[k]; c = car[k]
        # 투수가 옛날에 몇 타석 친 기록은 타자 카드로 안 만듦
        if kind == 'b' and k in PIT_KEYS and c['PA'] < 100: continue
        # 타자가 한두 경기 마운드에 선 기록은 투수 카드로 안 만듦(이대호 · 최정 · 강백호 등)
        if kind == 'p' and BAT_PA[k] >= 300 and c['G'] < 10: continue
        ys = [y for y, _ in ss]; y0, y1 = min(ys), max(ys)
        main_y = max(ss, key=lambda t: num(t[1][(hi if kind == 'b' else pi)('G')]))[0]
        if y1 >= 2025: main_y = 2026   # 지금 뛰는 선수 기본판 · 스페셜판은 '지금(2020년대)' 시대 — 1년차부터 나옴
        span = f'{y0}' if y0 == y1 else f'{y0}~{y1}'
        if kind == 'b':
            star = 2 if c['G'] >= 500 or c['H'] >= 500 else 1
            note = f"{span} · {int(c['G'])}경기 {int(c['H'])}안타 {int(c['HR'])}홈런"
            great = c['H'] >= 1200 or c['HR'] >= 200
        else:
            star = 2 if c['G'] >= 200 or c['W'] >= 40 or c['SV'] >= 50 else 1
            note = f"{span} · {int(c['G'])}경기 {int(c['W'])}승" + (f" {int(c['SV'])}세이브" if c['SV'] >= 20 else '') + (f" {int(c['HLD'])}홀드" if c['HLD'] >= 30 else '')
            great = c['W'] >= 100 or c['SV'] >= 150
        bid = kind + pid
        out[fr][bid] = [bid, nm, kind, star, era(main_y), 'base', note]
        big = 0
        for y, r in ss:
            tg = max(1, team_g[(y, r[1])]); tags = []; pts = 0
            if kind == 'b':
                pa, ab, h, hr, rbi = (num(r[hi(x)]) for x in ('PA', 'AB', 'H', 'HR', 'RBI'))
                avg = h / ab if ab else 0
                if pa >= tg * 3.1 and avg >= .300:
                    tags.append('타율 ' + f'{avg:.3f}'.lstrip('0')); pts += 4 if avg >= .370 else 3 if avg >= .350 else 2 if avg >= .330 else 1
                if hr >= 20: tags.append(f'{int(hr)}홈런'); pts += 3 if hr >= 40 else 2 if hr >= 30 else 1
                if rbi >= 100: tags.append(f'{int(rbi)}타점'); pts += 1
            else:
                w, sv, hd, ip, er = (num(r[pi(x)]) for x in ('W', 'SV', 'HLD', 'IP', 'ER'))
                eraa = er * 9 / ip if ip else 99
                if w >= 10: tags.append(f'{int(w)}승'); pts += 3 if w >= 18 else 2 if w >= 15 else 1
                if sv >= 20: tags.append(f'{int(sv)}세이브'); pts += 3 if sv >= 40 else 2 if sv >= 30 else 1
                if hd >= 20: tags.append(f'{int(hd)}홀드'); pts += 2 if hd >= 30 else 1
                if ip >= tg and eraa <= 3: tags.append(f'평균자책 {eraa:.2f}'); pts += 3 if eraa <= 2 else 2 if eraa <= 2.5 else 1
            if not tags: continue
            s = 5 if pts >= 4 else 4 if pts >= 2 else 3
            big += 2 if s == 5 else 1 if s == 4 else 0
            sid = f'{bid}@{y}'
            out[fr][sid] = [sid, nm, kind, s, era(y), 'season', f'{y} · ' + ' · '.join(tags)]
        # 레전드 스페셜판: 그 구단 통산이 크거나(1200안타 · 200홈런 · 100승 · 150세이브) 대단한 시즌이 많음(★5 두 번 또는 ★4 네 번 몫)
        if great or big >= 4:
            out[fr][bid + 's'] = [bid + 's', nm, kind, 5, era(main_y), 'sp', '레전드 · ' + note]

os.makedirs(os.path.join(ROOT, 'data', 'cards'), exist_ok=True)
for fr, cards in out.items():
    rows = sorted(cards.values(), key=lambda x: (x[1], x[0]))
    json.dump({'fr': fr, 'made': D.get('made'), 'cols': ['id', '이름', '타투', '별', '시대', '판', '설명'], 'cards': rows},
              open(os.path.join(ROOT, 'data', 'cards', fr + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    by = defaultdict(int); er = defaultdict(int); kd = defaultdict(int)
    for r in rows: by[r[3]] += 1; er[r[4]] += 1; kd[r[5]] += 1
    sz = os.path.getsize(os.path.join(ROOT, 'data', 'cards', fr + '.json')) // 1024
    print(fr, len(rows), dict(sorted(by.items())), dict(sorted(er.items())), dict(kd), f'{sz}KB')
