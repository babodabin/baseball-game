"""시즌 고르기 자료 만들기 (형 2026-12-25) — 해마다 실제 리그 · 팀 · 선수 · 능력치
   python tools/make_seasons.py [시작년 끝년]   → data/seasons/<년>.json
   재료: data/kbo-records.json(기록) · data/kbo-history-extra.json(수비 위치 2001~ · 투타 · 포지션 구분)
   능력치: 그 시즌 리그 안 백분위 → 지금 게임 선수 능력치 분포의 같은 자리(tools/live_update.js 와 같은 방식).
     타자 정확 = 타율 70% + 삼진 적음 30% · 파워 = 순장타 50% + 홈런율 50% · 선구 = 볼넷율 50% + 출루-타율 50%
     주루 = 3루타율(도루 기록 없음) 반 + 포지션 중간값 반 · 수비 = 포지션 중간값
     투수 제구 = 볼넷 적음 · 변화 = 삼진 50% + 피안타 적음 30% + 피홈런 적음 20% · 체력 = 선발 이닝/경기 · 구속 = 삼진 쪽으로 조금
     표본이 적으면 교체 선수 수준(25%)으로 당김. 나이는 기록에 없어서 첫 1군 해 22세로 셈.
   한 팀 명단 = 그 해 그 팀 1군 선수 전원(많이 뛴 순, 최대 45명)."""
import json, os, sys, random
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(__file__), '..')
D = json.load(open(os.path.join(ROOT, 'data', 'kbo-records.json'), encoding='utf-8'))
try: X = json.load(open(os.path.join(ROOT, 'data', 'kbo-history-extra.json'), encoding='utf-8'))
except Exception: X = {'def': {}, 'det': {}}
HC = D['hit']['cols']; PC = D['pit']['cols']
hi = lambda c: HC.index(c); pi = lambda c: PC.index(c)
FR = {'LG': 'LG', 'MBC': 'LG', 'KIA': 'KIA', '해태': 'KIA', '두산': 'DS', 'OB': 'DS', 'SSG': 'SSG', 'SK': 'SSG',
      '키움': 'KW', '넥센': 'KW', '우리': 'KW', '히어로즈': 'KW', '한화': 'HH', '빙그레': 'HH', '롯데': 'LT', '삼성': 'SS', 'NC': 'NC', 'KT': 'KT'}
POS = {'포수': 'C', '1루수': '1B', '2루수': '2B', '3루수': '3B', '유격수': 'SS', '좌익수': 'LF', '중견수': 'CF', '우익수': 'RF', '지명타자': 'DH'}
# 지금 게임 실제 선수 능력치 분포(2026-12-25, 실황 새 게임 221 타자 · 215 투수) — 2 · 10 · 25 · 50 · 75 · 90 · 98%
QS = [.02, .10, .25, .50, .75, .90, .98]
G = {'con': [55, 59, 61, 66, 72, 76, 84], 'pow': [41, 48, 52, 58, 67, 78, 86], 'spd': [40, 45, 55, 62, 70, 80, 88],
     'def': [60, 60, 64, 70, 74, 78, 86], 'eye': [52, 56, 58, 61, 68, 76, 84],
     'velo': [141, 141, 143, 145, 148, 149, 152], 'ctl': [55, 59, 62, 70, 74, 78, 84], 'brk': [56, 59, 65, 74, 76, 78, 82], 'sta': [52, 52, 53, 55, 72, 76, 82]}
SPD_POS = {'C': 45, '1B': 50, 'DH': 48, '3B': 58, 'LF': 64, 'RF': 64, '2B': 70, 'SS': 72, 'CF': 78}
DEF_POS = {'C': 70, '1B': 66, 'DH': 60, '3B': 70, 'LF': 68, 'RF': 70, '2B': 72, 'SS': 74, 'CF': 74}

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

def at(key, q):
    q = max(0.0, min(1.0, q)); xs = QS; ys = G[key]
    if q <= xs[0]: return ys[0]
    if q >= xs[-1]: return ys[-1]
    for i in range(len(xs) - 1):
        if xs[i] <= q <= xs[i + 1]:
            t = (q - xs[i]) / (xs[i + 1] - xs[i]); return round(ys[i] + (ys[i + 1] - ys[i]) * t)

def pct(vals, x):
    v = sorted(vals); n = len(v)
    if n < 2: return .5
    i = sum(1 for a in v if a < x); return i / (n - 1)

first_year = {}
for k in ('hit', 'pit'):
    for y, rows in D[k].items():
        if not y.isdigit(): continue
        for pid in rows: first_year[pid] = min(first_year.get(pid, 9999), int(y))

def build(y):
    H = D['hit'].get(str(y), {}); P = D['pit'].get(str(y), {})
    hs = {}
    for pid, r in H.items():
        pa = num(r[hi('PA')]); ab = num(r[hi('AB')]) or 1; h = num(r[hi('H')]); d2 = num(r[hi('2B')]); d3 = num(r[hi('3B')]); hr = num(r[hi('HR')])
        bb = num(r[hi('BB')]); so = num(r[hi('SO')]); obp = num(r[hi('OBP')]); avg = h / ab; slg = (h + d2 + 2 * d3 + 3 * hr) / ab
        hs[pid] = dict(pa=pa, avg=avg, k=so / (pa or 1), iso=slg - avg, hrp=hr / (pa or 1), bbp=bb / (pa or 1), oa=obp - avg, t3=d3 / (pa or 1))
    ps = {}
    for pid, r in P.items():
        ip = num(r[pi('IP')]) or 0.1; g = num(r[pi('G')]); gs = num(r[pi('GS')]); sv = num(r[pi('SV')])
        if gs == 0 and g >= 5 and ip / g >= 3.5: gs = g * min(1, (ip / g - 2) / 4)   # 옛 시즌은 선발 경기 기록이 없음 → 경기당 이닝으로
        ps[pid] = dict(ip=ip, g=g, gs=gs, sv=sv, bb9=num(r[pi('BB')]) * 9 / ip, k9=num(r[pi('SO')]) * 9 / ip, h9=num(r[pi('H')]) * 9 / ip, hr9=num(r[pi('HR')]) * 9 / ip, ipgs=ip / gs if gs else 0)
    HQ = [s for s in hs.values() if s['pa'] >= 50] or list(hs.values()); PQ = [s for s in ps.values() if s['ip'] >= 20] or list(ps.values())
    L = lambda f, Q: [f(s) for s in Q]
    defy = X.get('def', {}).get(str(y), {})
    teams = defaultdict(lambda: {'bat': [], 'pit': []}); tg = defaultdict(int)
    for pid, r in H.items(): tg[r[1]] = max(tg[r[1]], int(num(r[hi('G')])))
    pit_ids = set(P.keys())
    # 타자
    for pid, r in H.items():
        s = hs[pid]
        if pid in pit_ids and s['pa'] < 30: continue          # 투수 타석
        det = X.get('det', {}).get(pid, {})
        if pid in pit_ids and s['pa'] < 100 and '투' in str(det.get('pos', '')): continue
        conf = min(1, s['pa'] / 400); sh = lambda x: .25 + (x - .25) * conf
        qc = sh(pct(L(lambda a: a['avg'], HQ), s['avg']) * .7 + (1 - pct(L(lambda a: a['k'], HQ), s['k'])) * .3)
        qp = sh(pct(L(lambda a: a['iso'], HQ), s['iso']) * .5 + pct(L(lambda a: a['hrp'], HQ), s['hrp']) * .5)
        qe = sh(pct(L(lambda a: a['bbp'], HQ), s['bbp']) * .5 + pct(L(lambda a: a['oa'], HQ), s['oa']) * .5)
        dp = defy.get(pid)
        pos = POS.get(max(dp, key=lambda x: x[1])[0], '') if dp else ''
        coarse = str(det.get('pos', ''))
        hand = str(det.get('hand', '')); bats = '좌' if '좌타' in hand else '양' if '양타' in hand else '우'
        teams[r[1]]['bat'].append({'pid': pid, 'name': r[0], 'pos': pos, 'coarse': coarse, 'bats': bats, 'w': s['pa'], 'qc': qc, 'qp': qp, 'qe': qe,
                                   'qs': pct(L(lambda a: a['t3'], HQ), s['t3']) if s['pa'] >= 100 else .5})
    # 투수
    for pid, r in P.items():
        s = ps[pid]
        if pid in H and hs[pid]['pa'] >= 300 and s['g'] < 10: continue   # 타자의 등판
        sp = s['gs'] >= max(3, s['g'] / 2); conf = min(1, s['ip'] / (120 if sp else 50)); sh = lambda x: .25 + (x - .25) * conf
        qc = sh(1 - pct(L(lambda a: a['bb9'], PQ), s['bb9']))
        qb = sh(pct(L(lambda a: a['k9'], PQ), s['k9']) * .5 + (1 - pct(L(lambda a: a['h9'], PQ), s['h9'])) * .3 + (1 - pct(L(lambda a: a['hr9'], PQ), s['hr9'])) * .2)
        SPQ = [a for a in PQ if a['gs'] >= 5]
        qs = sh(pct(L(lambda a: a['ipgs'], SPQ), s['ipgs'])) if sp and SPQ else .3
        qv = .5 + (pct(L(lambda a: a['k9'], PQ), s['k9']) - .5) * .5
        role = '선발' if sp else ('마무리' if s['sv'] >= 10 else '불펜')
        det = X.get('det', {}).get(pid, {}); hand = str(det.get('hand', '')); thr = '좌' if hand.startswith('좌') else '우'
        teams[r[1]]['pit'].append({'pid': pid, 'name': r[0], 'role': role, 'thr': thr, 'w': s['ip'] * 3, 'qc': qc, 'qb': qb, 'qs': qs, 'qv': qv})
    out = []
    for tn, T in teams.items():
        bats = sorted(T['bat'], key=lambda a: -a['w']); pits = sorted(T['pit'], key=lambda a: -a['w'])
        # 마무리는 팀에 한 명(세이브 가장 많은)
        cl = [p for p in pits if p['role'] == '마무리']
        for p in cl[1:]: p['role'] = '불펜'
        # 포지션 없는 타자(2000년 이전 · 기록 없음): 팀 안에서 비어 있는 자리부터
        need_in = ['SS', '2B', '3B', '1B']; need_out = ['CF', 'RF', 'LF']; taken = defaultdict(int)
        for b in bats:
            if b['pos']: taken[b['pos']] += 1
        for b in bats:
            if b['pos']: continue
            c = b['coarse']
            if '포수' in c: b['pos'] = 'C'
            elif '외야' in c: b['pos'] = min(need_out, key=lambda p: taken[p])
            else: b['pos'] = min(need_in, key=lambda p: taken[p])
            taken[b['pos']] += 1
        if not any(b['pos'] == 'C' for b in bats[:20]) and bats:
            min(bats[:20], key=lambda b: b['qp'])['pos'] = 'C'
        cap_b = min(len(bats), 25); cap_p = min(len(pits), 45 - cap_b)
        bats = bats[:cap_b]; pits = pits[:cap_p]
        rb = []; rp = []
        for b in bats:
            age = max(19, min(44, 22 + y - first_year.get(b['pid'], y)))
            spd = round((at('spd', b['qs']) + SPD_POS.get(b['pos'], 60)) / 2)
            rb.append([[b['name'], b['name'], b['pos'], b['bats'], at('con', b['qc']), at('pow', b['qp']), spd, DEF_POS.get(b['pos'], 68), at('eye', b['qe'])], age, b['pid']])
        for p in pits:
            age = max(19, min(44, 22 + y - first_year.get(p['pid'], y)))
            sta = at('sta', .72 + .26 * p['qs']) if p['role'] == '선발' else 52   # 게임 선발 체력은 분포 위쪽(72~82)
            rp.append([[p['name'], p['name'], p['role'], p['thr'], at('velo', p['qv']), at('ctl', p['qc']), at('brk', p['qb']), sta], age, p['pid']])
        # 같은 팀 같은 이름 → 이름 뒤 (해당 선수 번호 끝 2자리)
        cnt = defaultdict(int)
        for x in rb + rp: cnt[x[0][0]] += 1
        for x in rb + rp:
            if cnt[x[0][0]] > 1: x[0][0] = x[0][1] = x[0][0] + '(' + x[2][-2:] + ')'
        out.append({'team': tn, 'fr': FR.get(tn), 'games': tg[tn], 'bat': rb, 'pit': rp})
    out.sort(key=lambda t: t['team'])
    return {'year': y, 'teams': out, 'made': D.get('made'), 'cols': {'bat': ['이름', '실명', '포지션', '타', '정확', '파워', '주루', '수비', '선구'], 'pit': ['이름', '실명', '보직', '투', '구속', '제구', '변화', '체력'], 'row': ['선수', '나이', 'KBO id']}}

if __name__ == '__main__':
    a = int(sys.argv[1]) if len(sys.argv) > 1 else 1982; b = int(sys.argv[2]) if len(sys.argv) > 2 else 2026
    os.makedirs(os.path.join(ROOT, 'data', 'seasons'), exist_ok=True)
    for y in range(a, b + 1):
        if str(y) not in D['hit']: continue
        S = build(y)
        fn = os.path.join(ROOT, 'data', 'seasons', f'{y}.json')
        json.dump(S, open(fn, 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
        print(y, len(S['teams']), '팀', ' '.join(f"{t['team']}{len(t['bat'])}/{len(t['pit'])}" for t in S['teams']), f'{os.path.getsize(fn) // 1024}KB')
