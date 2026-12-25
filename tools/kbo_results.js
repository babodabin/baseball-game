/* KBO 실제 경기 결과 → data/results.json (형 2026-12-25: 실제로 우리 팀이 이긴 날은 카드 팩 +1, 3월 개막부터)
   쓰는 법:  node tools/kbo_results.js [년]      — GitHub Actions(.github/workflows/kbo-results.yml)가 매일 밤 돌림
   결과 = {made, season, days:{'2027-03-28':{LG:'W', DS:'L', ...}}} — 같은 날 두 경기면 한 번이라도 이기면 W */
'use strict';
const fs = require('fs'), path = require('path');
const URL = 'https://www.koreabaseball.com/ws/Schedule.asmx/GetScheduleList';
const TID = {LG:'LG', '두산':'DS', KIA:'KIA', '삼성':'SS', '한화':'HH', '롯데':'LT', SSG:'SSG', NC:'NC', KT:'KT', '키움':'KW'};
const strip = s => String(s || '').replace(/<[^>]+>/g, '').trim();

async function month(year, m){
  const body = new URLSearchParams({leId:'1', srIdList:'0,9,6', seasonId:String(year), gameMonth:String(m).padStart(2, '0'), teamId:''});
  const r = await fetch(URL, {method:'POST', body, headers:{'Content-Type':'application/x-www-form-urlencoded; charset=UTF-8', 'X-Requested-With':'XMLHttpRequest', Referer:'https://www.koreabaseball.com/Schedule/Schedule.aspx'}});
  if(!r.ok) throw new Error('HTTP ' + r.status);
  const j = await r.json(), out = {};
  let day = null;
  for(const row of (j.rows || [])){
    for(const c of row.row){
      if(c.Class === 'day'){ const m2 = /(\d{2})\.(\d{2})/.exec(strip(c.Text)); if(m2) day = `${year}-${m2[1]}-${m2[2]}`; }
      if(c.Class === 'play' && day){
        const t = c.Text || '', teams = [...t.matchAll(/<span>([^<]+)<\/span>/g)].map(x => x[1]).filter(x => TID[x]);
        const sc = [...t.matchAll(/<span class="(win|lose|same)">(\d+)<\/span>/g)];
        if(teams.length < 2 || sc.length < 2) continue;   /* 아직 안 한 경기 · 취소 */
        const res = {win:'W', lose:'L', same:'D'}, d = out[day] = out[day] || {};
        [[teams[0], sc[0][1]], [teams[1], sc[1][1]]].forEach(([tn, k]) => { const id = TID[tn], v = res[k]; if(d[id] !== 'W') d[id] = v; });
      }
    }
  }
  return out;
}

(async function(){
  const now = new Date(Date.now() + 9 * 3600e3);   /* 한국 시간 */
  const year = +(process.argv[2] || now.getUTCFullYear());
  const file = path.join(__dirname, '..', 'data', 'results.json');
  let old = {}; try{ old = JSON.parse(fs.readFileSync(file, 'utf8')); }catch(_){ }
  const days = Object.assign({}, old.season === year ? old.days : {});
  for(let m = 3; m <= 11; m++){
    if(year === now.getUTCFullYear() && m > now.getUTCMonth() + 1) break;
    try{ Object.assign(days, await month(year, m)); }catch(e){ console.log('month', m, e.message); }
  }
  const next = {made:now.toISOString().slice(0, 10), season:year, days};
  const same = JSON.stringify(old.days || {}) === JSON.stringify(days) && old.season === year;
  if(same){ console.log('바뀐 것 없음', Object.keys(days).length, '일'); return; }
  fs.writeFileSync(file, JSON.stringify(next));
  console.log('saved', Object.keys(days).length, '일');
})();
