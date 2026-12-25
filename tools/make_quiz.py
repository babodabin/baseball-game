# 야구 퀴즈 자료(형 2026-12-25) — data/kbo-records.json · kbo-awards.txt · kbo-goldenglove.txt → data/quiz.json
# 해마다: 홈런 · 타점 · 안타 · 타율 · 다승 · 세이브 · 탈삼진 · 평균자책 1~5위(1위가 같은 기록이면 그 부문은 뺌) + MVP · 신인왕 · 골든글러브
import json, os, re
D = os.path.join(os.path.dirname(__file__), '..', 'data')
R = json.load(open(os.path.join(D, 'kbo-records.json'), encoding='utf-8'))
HC, PC = R['hit']['cols'], R['pit']['cols']
hi, pi = HC.index, PC.index
def num(x):
    try: return float(str(x).replace(',', ''))
    except: return 0.0
def ip(x):
    m = re.match(r'(\d+)(?:\s+(\d)/3)?', str(x)); return (int(m.group(1)) + (int(m.group(2) or 0)) / 3) if m else 0.0
out = {}
def top(rows, key, rev=True, fmt=lambda v: v):
    rows = sorted(rows, key=lambda r: r[key], reverse=rev)[:5]
    if len(rows) < 4 or rows[0][key] == rows[1][key]: return None
    return [[r['n'], r['t'], fmt(r[key])] for r in rows]
for y in sorted(R['hit'], key=lambda k: (not k.isdigit(), k)):
    if not y.isdigit(): continue
    H = [{'n': r[0], 't': r[1], 'G': num(r[hi('G')]), 'PA': num(r[hi('PA')]), 'AB': num(r[hi('AB')]), 'H': num(r[hi('H')]), 'HR': num(r[hi('HR')]), 'RBI': num(r[hi('RBI')])} for r in R['hit'][y].values()]
    P = [{'n': r[0], 't': r[1], 'G': num(r[pi('G')]), 'W': num(r[pi('W')]), 'SV': num(r[pi('SV')]), 'SO': num(r[pi('SO')]), 'IP': ip(r[pi('IP')]), 'ER': num(r[pi('ER')])} for r in R['pit'].get(y, {}).values()]
    if not H: continue
    gmax = max(h['G'] for h in H)
    q = [h for h in H if h['PA'] >= gmax * 3.1 and h['AB'] > 0]
    for h in q: h['AVG'] = round(h['H'] / h['AB'], 3)
    pq = [p for p in P if p['IP'] >= gmax]
    for p in pq: p['ERA'] = round(p['ER'] * 9 / p['IP'], 2)
    Y = {}
    for k, rows, key, rev, f in [('HR', H, 'HR', True, int), ('RBI', H, 'RBI', True, int), ('H', H, 'H', True, int), ('AVG', q, 'AVG', True, lambda v: f'{v:.3f}'.lstrip('0')),
                                 ('W', P, 'W', True, int), ('SV', P, 'SV', True, int), ('SO', P, 'SO', True, int), ('ERA', pq, 'ERA', False, lambda v: f'{v:.2f}')]:
        t = top(rows, key, rev, f)
        if t and (k != 'SV' or t[0][2] >= 10): Y[k] = t
    out[y] = Y
for line in open(os.path.join(D, 'kbo-awards.txt'), encoding='utf-8'):
    if line.startswith('#') or '|' not in line: continue
    k, y, n, t = line.strip().split('|')[:4]
    if k in ('MVP', '신인왕') and y in out: out[y][k] = [n, t]
for line in open(os.path.join(D, 'kbo-goldenglove.txt'), encoding='utf-8'):
    if line.startswith('#') or '|' not in line: continue
    y, pos, n, t = line.strip().split('|')[:4]
    if y in out: out[y].setdefault('GG', []).append([pos, n, t])
json.dump({'made': R.get('made'), 'years': out}, open(os.path.join(D, 'quiz.json'), 'w', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(out), '해', round(os.path.getsize(os.path.join(D, 'quiz.json')) / 1024), 'KB')
y = out.get('2016', {}); print({k: (v[0] if isinstance(v, list) and v and isinstance(v[0], list) else v) for k, v in y.items() if k != 'GG'})
