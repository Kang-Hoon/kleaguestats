// 감독 기록: data/match_coaches.csv(경기·팀별 감독, 징계 대행 병합 eff_*) + 경기 결과로 승·무·패·연속 기록을 계산한다.
// 범위: K리그1·K리그2·플레이오프(2013년 이후 수집). 감독 정보가 없는 경기는 집계하지 않고 연속 기록도 끊는다.
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory();
  else root.Managers = factory();
})(typeof self !== 'undefined' ? self : this, function () {
  function build(model, coaches) {
    const cof = new Map();
    (coaches || []).forEach(r => cof.set(r.match_id + '|' + r.team, { id: r.eff_id || r.coach_id, name: r.eff_name || r.name }));
    const played = model.matches.filter(m => m.home_score !== null && m.away_score !== null)
      .sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : a.match_id < b.match_id ? -1 : 1));
    const rows = [], idx = new Map();
    played.forEach(m => [m.home_team, m.away_team].forEach(team => {
      const i = idx.get(team) || 0; idx.set(team, i + 1);
      const c = cof.get(m.match_id + '|' + team); if (!c) return;
      const f = team === m.home_team ? m.home_score : m.away_score, a = team === m.home_team ? m.away_score : m.home_score;
      rows.push({ team, cid: c.id, name: c.name, date: m.date, season: m.season, league: m.league, f, a, i, res: f > a ? 'w' : f === a ? 'd' : 'l' });
    }));
    const names = new Map(); rows.forEach(r => names.set(r.cid, r.name));
    // 같은 팀·같은 감독의 연속(경기열 인접) 기록
    function tally(list) {
      const t = { n: 0, w: 0, d: 0, l: 0, gf: 0, ga: 0, first: null, last: null, bw: 0, bu: 0, bl: 0 };
      let prev = null, cw = 0, cu = 0, cl = 0;
      list.slice().sort((x, y) => (x.date < y.date ? -1 : x.date > y.date ? 1 : 0)).forEach(r => {
        t.n++; t[r.res]++; t.gf += r.f; t.ga += r.a; if (!t.first) t.first = r.date; t.last = r.date;
        const adj = prev && prev.team === r.team && prev.i + 1 === r.i;
        if (!adj) { cw = cu = cl = 0; }
        cw = r.res === 'w' ? cw + 1 : 0; cu = r.res !== 'l' ? cu + 1 : 0; cl = r.res === 'l' ? cl + 1 : 0;
        t.bw = Math.max(t.bw, cw); t.bu = Math.max(t.bu, cu); t.bl = Math.max(t.bl, cl); prev = r;
      });
      t.pct = t.n ? t.w / t.n : 0; return t;
    }
    const pass = (r, f) => (!f.team || r.team === f.team) && (!f.league || f.league === 'all' || r.league === f.league) && (f.season === undefined || f.season === 'all' || (f.season === 'modern' ? r.season >= 2013 : r.season === f.season));
    // 구단의 감독별 표 (필터: league, season)
    function teamTable(team, f) {
      f = Object.assign({}, f, { team });
      const by = new Map(); rows.forEach(r => { if (pass(r, f)) { if (!by.has(r.cid)) by.set(r.cid, []); by.get(r.cid).push(r); } });
      return Array.from(by, ([cid, l]) => ({ cid, name: names.get(cid), club: tally(l), total: tally(rows.filter(r => r.cid === cid)) }))
        .sort((a, b) => (a.club.first < b.club.first ? -1 : 1));
    }
    // 감독 한 명: 구단별, 시즌별, 통산
    function coach(cid) {
      const mine = rows.filter(r => r.cid === cid); if (!mine.length) return null;
      const group = keyFn => { const m = new Map(); mine.forEach(r => { const k = keyFn(r); if (!m.has(k)) m.set(k, []); m.get(k).push(r); }); return m; };
      const clubs = Array.from(group(r => r.team), ([team, l]) => ({ team, t: tally(l) })).sort((a, b) => (a.t.first < b.t.first ? -1 : 1));
      const seasons = Array.from(group(r => r.season + '|' + r.team), ([k, l]) => ({ season: +k.split('|')[0], team: k.split('|')[1], league: l[0].league, t: tally(l) })).sort((a, b) => a.season - b.season || (a.t.first < b.t.first ? -1 : 1));
      return { cid, name: names.get(cid), total: tally(mine), clubs, seasons };
    }
    return { rows, teamTable, coach, names };
  }
  return { build };
});
