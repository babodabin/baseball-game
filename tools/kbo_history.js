/* (kbo_collect.js 에서 가져온 도우미) KBO 공식 기록 모으기 — 실황 업데이트 · 3년 능력치 보정에 씀(사용자 2026-10-07: 원래 자료를 저장소에 남기기)
   쓰는 법:  node tools/kbo_collect.js 2024 2025 2026   → data/kbo-records.json
   koreabaseball.com 기록실(ASP.NET)을 시즌 · 팀별로 불러옴. 사이트가 동률 선수 순서를 그때그때 바꿔서 1쪽 · 2쪽을 따로 받으면
   겹치거나 빠지는 선수가 생김 → 팀마다 기본 순서 + 여러 정렬(많은 순 · 적은 순)을 받아 선수 ID 로 합치고, 인원이 3번 연속 같을 때까지 되풀이. */
'use strict';
const fs = require('fs'), path = require('path');
const BASE = 'https://www.koreabaseball.com';
const P = 'ctl00$ctl00$ctl00$cphContents$cphContents$cphContents$';
let cookie = '';

async function get(url){
  const r = await fetch(url, {headers:{cookie}});
  take(r); return await r.text();
}
function take(r){ const sc = r.headers.getSetCookie ? r.headers.getSetCookie() : []; sc.forEach(c => { const kv = c.split(';')[0]; const k = kv.split('=')[0]; cookie = cookie.split('; ').filter(x => x && x.split('=')[0] !== k).concat([kv]).join('; '); }); }
function decode(s){ return s.replace(/&amp;/g, '&').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&nbsp;/g, ' '); }
function strip(s){ return decode(s.replace(/<[^>]+>/g, '')).trim(); }
function form(html){
  const f = new URLSearchParams();
  for(const m of html.matchAll(/<input[^>]*type="hidden"[^>]*>/g)){ const n = (m[0].match(/name="([^"]+)"/) || [])[1], v = (m[0].match(/value="([^"]*)"/) || [, ''])[1]; if(n) f.set(n, decode(v)); }
  for(const m of html.matchAll(/<input[^>]*type="text"[^>]*>/g)){ const n = (m[0].match(/name="([^"]+)"/) || [])[1]; if(n) f.set(n, decode((m[0].match(/value="([^"]*)"/) || [, ''])[1])); }
  for(const m of html.matchAll(/<select[^>]*name="([^"]+)"[^>]*>([\s\S]*?)<\/select>/g)){
    const sel = (m[2].match(/<option[^>]*selected[^>]*value="([^"]*)"/) || m[2].match(/<option[^>]*value="([^"]*)"[^>]*selected/) || m[2].match(/<option[^>]*value="([^"]*)"/) || [, ''])[1];
    f.set(m[1], decode(sel));
  }
  return f;
}
async function post(url, html, sets, target){
  const f = form(html); Object.entries(sets).forEach(([k, v]) => f.set(k, v));
  f.set('__EVENTTARGET', target || ''); f.set('__EVENTARGUMENT', '');
  const r = await fetch(url, {method:'POST', body:f, headers:{'Content-Type':'application/x-www-form-urlencoded', cookie}});
  take(r); return await r.text();
}
function rows(html){
  const t = (html.match(/<table[^>]*class="tData01[^"]*"[^>]*>([\s\S]*?)<\/table>/) || html.match(/<table[^>]*>([\s\S]*?)<\/table>/) || [, ''])[1];
  const th = [...((t.match(/<thead>([\s\S]*?)<\/thead>/) || [, ''])[1]).matchAll(/<th[^>]*>([\s\S]*?)<\/th>/g)].map(m => strip(m[1]));
  const body = (t.match(/<tbody>([\s\S]*?)<\/tbody>/) || [, ''])[1];
  const out = [];
  for(const tr of body.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/g)){
    const id = (tr[1].match(/playerId=(\d+)/) || [])[1]; if(!id) continue;
    out.push([id].concat([...tr[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(m => strip(m[1]))));
  }
  const pages = [...html.matchAll(/<a[^>]*href="javascript:__doPostBack\('([^']+btnNo(\d+))'[^>]*>/g)].map(m => ({tg:m[1], n:m[2]})).filter(p => p.n !== '1');
  return {th, rows:out, pages};
}
function teamsOf(html){ const m = html.match(/<select[^>]*name="[^"]*ddlTeam\$ddlTeam"[^>]*>([\s\S]*?)<\/select>/); return m ? [...m[1].matchAll(/value="([^"]*)"/g)].map(x => x[1]).filter(Boolean) : []; }

async function once(page, season, cols, U){
  const url = BASE + page;
  let base = await get(url);
  base = await post(url, base, {[P + 'ddlSeason$ddlSeason']:String(season)}, P + 'ddlSeason$ddlSeason');
  const add = h => { const r = rows(h); if(r.th.length) U.th = r.th; r.rows.forEach(x => { U.rows[x[0]] = x; }); return r; };
  for(const tm of teamsOf(base)){
    const sets = {[P + 'ddlSeason$ddlSeason']:String(season), [P + 'ddlTeam$ddlTeam']:tm};
    const h = await post(url, base, sets, P + 'ddlTeam$ddlTeam');
    const r0 = add(h); for(const pg of r0.pages) add(await post(url, h, sets, pg.tg));
    for(const [c, o] of cols){
      const s2 = {...sets, [P + 'hfOrderByCol']:c, [P + 'hfOrderBy']:o};
      const h1 = await post(url, h, s2, P + 'lbtnOrderBy'); const r = add(h1);
      for(const pg of r.pages) add(await post(url, h1, s2, pg.tg));
    }
  }
}
async function all(page, season, cols){
  const U = {th:[], rows:{}}, hist = [];
  for(let i = 0; i < 6; i++){
    await once(page, season, cols, U); hist.push(Object.keys(U.rows).length);
    if(i >= 2 && hist[i] === hist[i - 1] && hist[i - 1] === hist[i - 2]) break;
  }
  console.log(page, season, hist.join(' → '));
  return U;
}
function pick(U, cols){
  const idx = cols.map(c => { const i = U.th.indexOf(c); if(i < 0) throw new Error('no column ' + c + ' in ' + U.th.join(',')); return i + 1; });
  const o = {}; Object.values(U.rows).forEach(x => { o[x[0]] = {n:x[2], t:x[3], v:idx.map(i => x[i])}; }); return o;
}

/* 지금 등록 선수 명단(선수 조회) — 팀마다 모든 쪽 · 3번 연속 같을 때까지. [id, 등번호, 이름, 팀, 포지션, 생년월일, 체격, 출신교] */
async function roster(){
  const url = BASE + '/Player/Search.aspx', out = {};
  for(let pass = 0, hist = []; pass < 6; pass++){
    let base = await get(url);
    const teams = (base.match(/<select[^>]*name="([^"]*ddlTeam)"[^>]*>([\s\S]*?)<\/select>/) || []);
    const tn = teams[1], codes = teams[2] ? [...teams[2].matchAll(/value="([^"]*)"/g)].map(x => x[1]).filter(Boolean) : [];
    for(const tm of codes){
      let h = await post(url, base, {[tn]:tm}, tn), seen = new Set(), guard = 0;
      while(guard++ < 30){
        const body = (h.match(/<tbody>([\s\S]*?)<\/tbody>/) || [, ''])[1];
        for(const tr of body.matchAll(/<tr[^>]*>([\s\S]*?)<\/tr>/g)){ const id = (tr[1].match(/playerId=(\d+)/) || [])[1]; if(!id) continue; out[id] = [id].concat([...tr[1].matchAll(/<td[^>]*>([\s\S]*?)<\/td>/g)].map(m => strip(m[1]))); }
        const hd = decode(h);   /* 쪽 버튼 href 의 따옴표가 &#39; 로 옴 */
        const pg = [...hd.matchAll(/__doPostBack\('([^']+btnNo(\d+))'/g)].map(m => ({tg:m[1], n:+m[2]})).filter(p => !seen.has(p.n));
        const cur = +((hd.match(/<a[^>]*class="on"[^>]*>(\d+)<\/a>/) || [])[1] || 1); seen.add(cur);
        let nx = pg.find(p => p.n === cur + 1);
        if(!nx){ const nb = (hd.match(/__doPostBack\('([^']+btnNext)'/) || [])[1]; if(nb && !seen.has(cur + 1)){ h = await post(url, h, {[tn]:tm}, nb); continue; } break; }
        h = await post(url, h, {[tn]:tm}, nx.tg);
      }
    }
    hist.push(Object.keys(out).length); console.log('roster', hist.join(' → '));
    if(pass >= 2 && hist[pass] === hist[pass - 1] && hist[pass - 1] === hist[pass - 2]) break;
  }
  return out;
}

/* 선수 상세(투타) — ids = ["bat:69212", "pit:...", ...] */
async function detail(ids){
  const out = {};
  for(const x of ids){
    const [kind, id] = x.split(':'), page = kind === 'pit' ? 'PitcherDetail' : 'HitterDetail';
    const h = await get(BASE + '/Record/Player/' + page + '/Basic.aspx?playerId=' + id);
    const hand = (h.match(/(우투|좌투|우언|좌언)(우타|좌타|양타)/) || [])[0] || '';
    const pos = (h.match(/포지션\s*:?\s*<\/strong>\s*<span[^>]*>([^<]+)/) || h.match(/포지션[^가-힣]*([가-힣]+수)/) || [])[1] || '';
    out[id] = {kind, hand, pos};
  }
  return out;
}
/* 수비 기록(포지션별 한 줄) — 팀마다 기본 순서 모든 쪽 */
async function defense(season){
  const url = BASE + '/Record/Player/Defense/Basic.aspx', out = {};
  let base = await get(url);
  base = await post(url, base, {[P + 'ddlSeason$ddlSeason']:String(season)}, P + 'ddlSeason$ddlSeason');
  for(let pass = 0, hist = []; pass < 4; pass++){
    for(const tm of teamsOf(base)){
      const sets = {[P + 'ddlSeason$ddlSeason']:String(season), [P + 'ddlTeam$ddlTeam']:tm};
      const h = await post(url, base, sets, P + 'ddlTeam$ddlTeam');
      const grab = hh => rows(hh).rows.forEach(x => { out[x[0] + '|' + x[4]] = x; });
      grab(h); for(const pg of rows(decode(h)).pages) grab(await post(url, h, sets, pg.tg));
    }
    hist.push(Object.keys(out).length); console.log('defense', hist.join(' → '));
    if(pass >= 1 && hist[pass] === hist[pass - 1]) break;
  }
  return out;
}


/* ── 시즌 고르기용 추가 자료 (형 2026-12-25) ──
   쓰는 법:  node tools/kbo_history.js          → data/kbo-history-extra.json (끊겨도 다시 돌리면 이어서)
   ① 수비 기록 2001~2026(시즌 · 선수별 포지션 · 경기) ② 모든 선수 상세(투타 · 포지션 내야수/외야수/포수/투수) */
const OUT = path.join(__dirname, '..', 'data', 'kbo-history-extra.json');
(async function(){
  let X = {made:'', def:{}, det:{}}; try{ X = JSON.parse(fs.readFileSync(OUT, 'utf8')); }catch(_){ }
  const saveX = () => { X.made = new Date().toISOString().slice(0, 10); fs.writeFileSync(OUT, JSON.stringify(X)); };
  for(let y = 2001; y <= 2026; y++){
    if(X.def[y]) continue;
    const F = await defense(y), rowsY = {};
    Object.values(F).forEach(r => { (rowsY[r[0]] = rowsY[r[0]] || []).push([r[4], +r[5] || 0]); });   /* id → [[포지션, 경기]] */
    X.def[y] = rowsY; saveX(); console.log('def', y, Object.keys(rowsY).length);
  }
  const R = JSON.parse(fs.readFileSync(path.join(__dirname, '..', 'data', 'kbo-records.json'), 'utf8'));
  const ids = new Set();
  ['hit', 'pit'].forEach(k => Object.keys(R[k]).forEach(y => { if(/^\d+$/.test(y)) Object.keys(R[k][y]).forEach(id => ids.add((k === 'pit' ? 'pit:' : 'bat:') + id)); }));
  const todo = [...ids].filter(x => !X.det[x.split(':')[1]]);
  console.log('detail todo', todo.length, '/', ids.size);
  for(let i = 0; i < todo.length; i++){
    try{ const D = await detail([todo[i]]); Object.assign(X.det, D); }catch(e){ console.log('fail', todo[i], e.message); }
    if(i % 50 === 49){ saveX(); console.log('detail', i + 1, '/', todo.length); }
  }
  saveX(); console.log('done det', Object.keys(X.det).length);
})();
