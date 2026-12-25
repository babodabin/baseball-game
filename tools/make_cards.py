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
# 골든글러브(data/kbo-goldenglove.txt) — 구단(전신 포함) · 이름별 횟수. 같은 구단 동명이인은 구분 못 함
GG = defaultdict(int)
GTEAM = {'LG': 'LG', 'MBC': 'LG', 'KIA': 'KIA', '해태': 'KIA', '두산': 'DS', 'OB': 'DS', 'SSG': 'SSG', 'SK': 'SSG', '키움': 'KW', '넥센': 'KW', '우리': 'KW', '히어로즈': 'KW',
         '한화': 'HH', '빙그레': 'HH', '롯데': 'LT', '삼성': 'SS', 'NC': 'NC', 'kt': 'KT', 'KT': 'KT'}
try:
    for line in open(os.path.join(ROOT, 'data', 'kbo-goldenglove.txt'), encoding='utf-8'):
        if line.startswith('#') or not line.strip(): continue
        y_, pos_, n_, t_ = line.strip().split('|')
        if t_ not in GTEAM: continue
        fr_ = GTEAM[t_]; hit = None
        for k_ in ('hit', 'pit'):   # 그 해 그 구단에서 뛴 같은 이름 선수(동명이인 구분)
            for pid_, r_ in D[k_].get(y_, {}).items():
                if r_[0] == n_ and TEAM2FR.get(r_[1]) == fr_: hit = pid_; break
            if hit: break
        if hit: GG[(fr_, hit)] += 1
except FileNotFoundError: pass
# MVP · 신인왕 · 영구결번(data/kbo-awards.txt) — 그 해 그 구단에서 뛴 같은 이름 선수(영구결번은 그 구단에서 가장 많이 뛴 같은 이름)
AW = defaultdict(list)
def find_pid(fr_, n_, y_=None):
    best = None; bg = -1
    for k_ in ('hit', 'pit'):
        for yy, rows_ in D[k_].items():
            if not yy.isdigit() or (y_ and yy != y_): continue
            for pid_, r_ in rows_.items():
                if r_[0] == n_ and TEAM2FR.get(r_[1]) == fr_:
                    g_ = num(r_[(HC if k_ == 'hit' else PC).index('G')])
                    if g_ > bg: bg = g_; best = pid_
    return best
try:
    for line in open(os.path.join(ROOT, 'data', 'kbo-awards.txt'), encoding='utf-8'):
        if line.startswith('#') or not line.strip(): continue
        kind_, y_, n_, t_ = line.strip().split('|')
        if t_ not in GTEAM: continue
        fr_ = GTEAM[t_]; pid_ = find_pid(fr_, n_, None if kind_ == '영구결번' else y_)
        if pid_: AW[(fr_, pid_)].append(kind_ if kind_ == '영구결번' else f'{y_} {kind_}')
except FileNotFoundError: pass
SMALL = {'SSG', 'KW', 'NC', 'KT'}   # 카드가 적은 구단(형 2026-12-25 "다른 선수도 추가 — 신인왕이든 뭐든") → 신인왕도 왕관 · 주전 시즌판으로 약 700장까지
TARGET = 700
REG = defaultdict(list)   # 구단 → [(경기 비중, 카드)]
CAND = defaultdict(list)  # 구단 → 왕관 후보
SC = {}                   # (구단, 카드 id) → 대단함 점수(별 나누기)
# 형(2026-12-25) "별 비율도 모든 구단 비슷하게": 왕관 빼고 구단 안 순위로 별을 나눔 — ★5 2.8% · ★4 8.5% · ★3 17% · ★2 15% · ★1 나머지(전체 카드 기준)
STAR_RATE = {5: .028, 4: .085, 3: .17, 2: .15}
DROP = defaultdict(list)  # 구단 → 왕관에서 빠진 후보(사유 있는 선수)
CROWN_RATE = .017         # 형(2026-12-25): 왕관 수 = 전체 카드 × 1.7%(LG 822장에 13~14장 기준) — 구단마다 왕관 비율을 같게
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
        SC[(fr, bid)] = ((c['H'] + c['HR'] * 3) if kind == 'b' else (c['W'] * 8 + c['SV'] * 5 + c['HLD'] * 2)) + c['G'] * .5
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
            if fr in SMALL:
                w_ = num(r[hi('PA')]) if kind == 'b' else num(r[pi('IP')]) * 3 + num(r[pi('G')]) * 2
                ok_ = (num(r[hi('PA')]) >= 100) if kind == 'b' else (num(r[pi('IP')]) >= 30 or num(r[pi('G')]) >= 20)
                if ok_ and not tags:
                    big_ = (num(r[hi('PA')]) >= 300) if kind == 'b' else (num(r[pi('IP')]) >= 80 or num(r[pi('G')]) >= 40)
                    if kind == 'b':
                        ab_ = num(r[hi('AB')]) or 1
                        line_ = f"{y} · 주전 · 타율 {num(r[hi('H')]) / ab_:.3f}".replace(' 0.', ' .') + f" · {int(num(r[hi('HR')]))}홈런"
                    else:
                        line_ = f"{y} · 주전 · {int(num(r[pi('G')]))}경기 {int(num(r[pi('W')]))}승" + (f" {int(num(r[pi('SV')]))}세이브" if num(r[pi('SV')]) >= 5 else '') + (f" {int(num(r[pi('HLD')]))}홀드" if num(r[pi('HLD')]) >= 5 else '')
                    REG[fr].append((w_, [f'{bid}@{y}r', nm, kind, 2 if big_ else 1, era(y), 'season', line_]))
                    SC[(fr, f'{bid}@{y}r')] = w_
            if not tags: continue
            s = 5 if pts >= 4 else 4 if pts >= 2 else 3
            big += 2 if s == 5 else 1 if s == 4 else 0
            sid = f'{bid}@{y}'
            out[fr][sid] = [sid, nm, kind, s, era(y), 'season', f'{y} · ' + ' · '.join(tags)]
            SC[(fr, sid)] = 10000 + pts * 1000 + ((num(r[hi('HR')]) * 10 + num(r[hi('H')])) if kind == 'b' else (num(r[pi('W')]) * 20 + num(r[pi('SV')]) * 10 + num(r[pi('SO')])))
        # 레전드 스페셜판: 그 구단 통산이 크거나(1200안타 · 200홈런 · 100승 · 150세이브) 대단한 시즌이 많음(★5 두 번 또는 ★4 네 번 몫)
        # 👑 왕관 후보(형 2026-12-25): 우선순위 — 영구결번 > MVP > 구단 레전드 > 골든글러브 많이 > 신인왕 > 골든글러브 1~2 > 통산 기록
        aw_ = AW.get((fr, pid), []); ggn = GG.get((fr, pid), 0); legend = great or big >= 4
        why = []
        if any(a_ == '영구결번' for a_ in aw_): why.append('영구결번')
        why += [a_ for a_ in aw_ if 'MVP' in a_]
        if legend: why.append('구단 레전드')
        if ggn: why.append(f'골든글러브 {ggn}회')
        why += [a_ for a_ in aw_ if '신인왕' in a_]
        cscore = (c['H'] + c['HR'] * 3) if kind == 'b' else (c['W'] * 8 + c['SV'] * 5 + c['HLD'] * 2)
        pri = (1e6 if '영구결번' in why else 0) + 2e5 * sum(1 for a_ in aw_ if 'MVP' in a_) + (1e5 if legend else 0) + 2e4 * ggn + (1e4 if any('신인왕' in a_ for a_ in aw_) else 0) + cscore
        CAND[fr].append((pri, bid, nm, kind, era(main_y), why, note, legend))

for fr in SMALL:
    need = TARGET - len(out[fr])
    for w_, card in sorted(REG[fr], key=lambda x: -x[0])[:max(0, need)]:
        out[fr][card[0]] = card
for fr in FR:
    quota = max(6, round(len(out[fr]) * CROWN_RATE))
    seen_ = set(); i = -1
    for (pri, bid, nm, kind, er_, why, note, legend) in sorted(CAND[fr], key=lambda x: -x[0]):
        if bid[1:] in seen_: continue   # 투타 겸업(같은 선수 번호)은 한 장 — 점수 높은 쪽
        seen_.add(bid[1:]); i += 1
        if i < quota:
            out[fr][bid + 's'] = [bid + 's', nm, kind, 6, er_, 'crown', '👑 ' + (' · '.join(why) if why else '통산 기록') + ' · ' + note]
        else:
            if legend:   # 왕관에서 빠진 레전드는 ★5 스페셜판(예전과 같은 id)
                out[fr][bid + 's'] = [bid + 's', nm, kind, 5, er_, 'sp', '레전드 · ' + note]
                SC[(fr, bid + 's')] = 1e7 + pri
            if why: DROP[fr].append((nm, ' · '.join(why), legend))
os.makedirs(os.path.join(ROOT, 'data', 'cards'), exist_ok=True)
for fr in FR:
    allc = list(out[fr].values()); N = len(allc)
    rest = sorted([c_ for c_ in allc if c_[5] != 'crown'], key=lambda c_: -SC.get((fr, c_[0]), 0))
    i0 = 0
    for st in (5, 4, 3, 2):
        k = round(N * STAR_RATE[st])
        for c_ in rest[i0:i0 + k]: c_[3] = st
        i0 += k
    for c_ in rest[i0:]: c_[3] = 1
with open(os.path.join(ROOT, 'data', 'cards', '_crown_report.txt'), 'w', encoding='utf-8') as fh:
    for fr in FR:
        fh.write(f'## {fr} 왕관에서 빠진 선수 {len(DROP[fr])}명\n')
        for nm, why, lg in DROP[fr]: fh.write(f"{nm} | {why}{' | ★5 스페셜판으로 남음' if lg else ''}\n")
for fr, cards in out.items():
    rows = sorted(cards.values(), key=lambda x: (x[1], x[0]))
    json.dump({'fr': fr, 'made': D.get('made'), 'cols': ['id', '이름', '타투', '별', '시대', '판', '설명'], 'cards': rows},
              open(os.path.join(ROOT, 'data', 'cards', fr + '.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
    by = defaultdict(int); er = defaultdict(int); kd = defaultdict(int)
    for r in rows: by[r[3]] += 1; er[r[4]] += 1; kd[r[5]] += 1
    sz = os.path.getsize(os.path.join(ROOT, 'data', 'cards', fr + '.json')) // 1024
    print(fr, len(rows), dict(sorted(by.items())), dict(sorted(er.items())), dict(kd), f'{sz}KB')
