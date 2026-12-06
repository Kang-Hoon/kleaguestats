/* 기록 도전: 다가오는 경기에서 선수·팀이 달성할 수 있는 기록을 계산한다.
 * 모든 값은 수집된 경기(data/*.csv)에서만 계산하고, 라인업·부상은 알 수 없으므로 "~하면"으로만 표현한다.
 * 연속 기록은 수집된 경기만 이어서 세므로, 경기 상세가 빠진 경기는 연속을 끊는 것으로 본다(실제보다 짧게 잡힘). */
(function (root, factory) {
  if (typeof module === 'object' && module.exports) module.exports = factory(require('./records.js'));
  else root.Challenges = factory(root.Records);
})(typeof self !== 'undefined' ? self : this, function (R) {
  const CH_TOP = 10, CLUB_TOP = 5, RECENT = 5, CLUB_MIN_SEASONS = 3;   // 역대는 10위, 구단은 5위까지. 구단 비교는 3시즌 이상 수집된 구단만
  const GOAL_MS = [10, 20, 30, 50, 70, 100, 150, 200], APP_MS = [50, 100, 150, 200, 250, 300, 400, 500], AST_MS = [10, 20, 30, 50, 70, 100];
  const AGE_KINDS = [['goalA', '득점', '최연소'], ['goalO', '득점', '최고령'], ['assistA', '도움', '최연소'], ['assistO', '도움', '최고령'], ['appA', '출장', '최연소'], ['appO', '출장', '최고령']];

  function compute(model, fixtures, today, bench, coaches) {
    const P = pid => model.players.get(pid);
    const keyOf = pid => { const p = P(pid); return p && p.kleague_id ? 'k' + p.kleague_id : pid; };
    const nameOfKey = new Map();
    const evs = m => model.eventsByMatch.get(m.match_id) || [];
    const played = model.matches.filter(m => m.home_score !== null && m.away_score !== null && m.league !== '코리아컵')   // 코리아컵은 K리그 연속·통산 도전 계산에서 제외
      .sort((a, b) => (a.date < b.date ? -1 : a.date > b.date ? 1 : a.match_id < b.match_id ? -1 : 1));

    // ---- 한 번의 훑기: 팀별 경기열, 시즌별/통산 합계, 연속 기록 ----
    const seqOf = new Map();                       // 팀 → 경기 목록(시간순)
    const addSeq = (t, m) => { if (!seqOf.has(t)) seqOf.set(t, []); seqOf.get(t).push(m); };
    const career = new Map();                      // `${team}|${key}` → {goals, assists, apps}; `|${key}` → 전체 합산
    const seasonTot = new Map();                   // `${team}|${season}|${key}` / `|${season}|${key}`
    const firstSeason = new Map(), firstSeasonClub = new Map();
    const bump = (map, k, f, n) => { let o = map.get(k); if (!o) map.set(k, o = { goals: 0, assists: 0, apps: 0 }); o[f] += n; };
    const info = new Map();                        // 경기별: 득점 선수 집합, 선발 GK
    played.forEach(m => {
      addSeq(m.home_team, m); addSeq(m.away_team, m);
      const list = evs(m), scorers = new Map(), seen = new Set(), gk = new Map(), outs = new Set();
      list.forEach(e => {
        const key = keyOf(e.player_id);
        if (e.player_id && !nameOfKey.has(key) && P(e.player_id)) nameOfKey.set(key, P(e.player_id).name);
        if ((e.type === 'START' || e.type === 'SUB_IN') && !seen.has(e.team + key)) {
          seen.add(e.team + key);
          bump(career, e.team + '|' + key, 'apps', 1); bump(career, '|' + key, 'apps', 1);
          if (!firstSeason.has(key) || firstSeason.get(key) > m.season) firstSeason.set(key, m.season);
          const ck = e.team + '|' + key; if (!firstSeasonClub.has(ck) || firstSeasonClub.get(ck) > m.season) firstSeasonClub.set(ck, m.season);
          if (e.type === 'START' && P(e.player_id) && P(e.player_id).position === 'GK') gk.set(e.team, key);
        }
        if (e.type === 'SUB_OUT' || e.type === 'RED') outs.add(e.team + key);
        if (e.type === 'GOAL') {
          scorers.set(e.team, (scorers.get(e.team) || new Set()).add(key));
          [e.team + '|', '|'].forEach(pre => { bump(career, pre + key, 'goals', 1); bump(seasonTot, pre + m.season + '|' + key, 'goals', 1); });
          if (e.related_player_id) {
            const ak = keyOf(e.related_player_id);
            if (!nameOfKey.has(ak) && P(e.related_player_id)) nameOfKey.set(ak, P(e.related_player_id).name);
            [e.team + '|', '|'].forEach(pre => { bump(career, pre + ak, 'assists', 1); bump(seasonTot, pre + m.season + '|' + ak, 'assists', 1); });
          }
        }
      });
      gk.forEach((key, team) => { if (outs.has(team + key)) gk.delete(team); });
      info.set(m.match_id, { has: list.length > 0, scorers, gk });
    });

    // ---- 연속 기록 계산 ----
    const sideOf = (m, t) => t === m.home_team ? { f: m.home_score, a: m.away_score } : { f: m.away_score, a: m.home_score };
    // 팀 연속: win / unbeaten / clean / scored
    const TEAM_STREAKS = [
      ['win', '연승', s => s.f > s.a, '승리하면', n => n + '연승'],
      ['unbeaten', '연속 무패', s => s.f >= s.a, '패하지 않으면', n => n + '경기 연속 무패'],
      ['clean', '연속 무실점', s => s.a === 0, '무실점으로 이기거나 비기면', n => n + '경기 연속 무실점'],
      ['scored', '연속 득점 경기', s => s.f > 0, '득점하면', n => n + '경기 연속 득점'],
    ];
    function runsOf(seq, ok) {                      // 최고 기록(+ 끝 경기)과 현재 진행 중인 연속
      let cur = 0, best = { n: 0, end: null }, startIdx = 0;
      seq.forEach((v, i) => { if (ok(v)) { cur++; if (cur > best.n) best = { n: cur, end: i, start: i - cur + 1 }; } else cur = 0; });
      return { best, cur };
    }
    const teamBest = { club: new Map(), all: {} };
    TEAM_STREAKS.forEach(([id, , ok]) => {
      teamBest.all[id] = { n: 0 };
      seqOf.forEach((seq, team) => {
        const r = runsOf(seq, m => ok(sideOf(m, team)));
        teamBest.club.set(team + '|' + id, r.best.n ? { n: r.best.n, from: seq[r.best.start].date, to: seq[r.best.end].date } : { n: 0 });
        if (r.best.n > teamBest.all[id].n) teamBest.all[id] = { n: r.best.n, team, from: seq[r.best.start].date, to: seq[r.best.end].date };
      });
    });
    // 선수 연속: 득점 경기 / GK 무실점 경기 — 팀 경기열을 따라 세고, 상세 기록이 없는 경기는 끊는다
    const plBest = { score: { club: new Map(), all: { n: 0 } }, gk: { club: new Map(), all: { n: 0 } } };
    const curStreak = { score: new Map(), gk: new Map() };   // `${team}|${key}` → 현재 진행 중인 연속
    seqOf.forEach((seq, team) => {
      const runS = new Map(), runG = new Map();
      const finish = (map, kind, key, run, i) => {
        if (!run) return;
        const rec = { n: run, key, from: seq[i - run].date, to: seq[i - 1].date };
        const cb = plBest[kind].club.get(team); if (!cb || rec.n > cb.n) plBest[kind].club.set(team, rec);
        if (rec.n > plBest[kind].all.n) plBest[kind].all = Object.assign({ team }, rec);
      };
      seq.forEach((m, i) => {
        const inf = info.get(m.match_id), sc = inf.has && inf.scorers.get(team) || new Set();
        const cleanGk = inf.has && sideOf(m, team).a === 0 ? inf.gk.get(team) : null;
        [[runS, 'score', k => sc.has(k)], [runG, 'gk', k => cleanGk === k]].forEach(([run, kind, hit]) => {
          run.forEach((n, k) => { if (!hit(k)) { finish(run, kind, k, n, i); run.delete(k); } });
          if (kind === 'score') sc.forEach(k => run.set(k, (run.get(k) || 0) + 1));
          else if (cleanGk) run.set(cleanGk, (run.get(cleanGk) || 0) + 1);
        });
      });
      [[runS, 'score'], [runG, 'gk']].forEach(([run, kind]) => run.forEach((n, k) => {
        finish(run, kind, k, n, seq.length); curStreak[kind].set(team + '|' + k, n);
      }));
    });

    // ---- 시즌 최다 득점·도움 기록 (구단 / 역대) ----
    const seasonBest = { club: new Map(), all: { goals: { n: 0 }, assists: { n: 0 } } };
    seasonTot.forEach((v, k) => {
      const [team, season, key] = k.split('|');
      ['goals', 'assists'].forEach(f => {
        if (!v[f]) return;
        const rec = { n: v[f], key, season: +season, team };
        if (team) { const ck = team + '|' + f, cur = seasonBest.club.get(ck); if (!cur || v[f] > cur.n) seasonBest.club.set(ck, rec); }
        else if (v[f] > seasonBest.all[f].n) seasonBest.all[f] = rec;
      });
    });

    // ---- 나이 기록 순위 (역대 / 구단) ----
    const baseAll = R.query(model, { league: 'all' }).ageItems;
    const baseClub = new Map();
    const clubAge = team => { if (!baseClub.has(team)) baseClub.set(team, R.query(model, { team, league: 'all' }).ageItems); return baseClub.get(team); };
    const nm = key => nameOfKey.get(key) || key;
    const ageText = R.ageText;
    function ageRank(list, key, age, asc, top) {
      const mine = list.find(it => keyOf(it.pid) === key);
      if (mine && (asc ? mine.a.total <= age.total : mine.a.total >= age.total)) return null;   // 이미 더 좋은 기록이 있음
      const others = list.filter(it => it !== mine);
      const rank = others.filter(it => asc ? it.a.total < age.total : it.a.total > age.total).length + 1;
      return rank > (top || CH_TOP) ? null : { rank, holder: others[rank - 1] };
    }

    // 벤치 미출전 엔트리 (data/bench.csv): 팀별 목록 + kleague_id → player_id
    const mdate = new Map(model.matches.map(m => [m.match_id, m.date])), benchOf = new Map(), pidsOfK = new Map();
    (bench || []).forEach(b => { const d = mdate.get(b.match_id); if (!d) return; if (!benchOf.has(b.team)) benchOf.set(b.team, []); benchOf.get(b.team).push({ date: d, kid: b.kleague_id }); });
    model.players.forEach((p, pid) => { if (p.kleague_id) { if (!pidsOfK.has(p.kleague_id)) pidsOfK.set(p.kleague_id, []); pidsOfK.get(p.kleague_id).push(pid); } });
    const pidOfK = (k, team) => { const l = pidsOfK.get(k) || []; const sy = pid => +(pid.match(/-(\d{2})-/) || [0, 0])[1]; const c = l.filter(pid => (P(pid) || {}).team === team); return (c.length ? c : l).slice().sort((a, b) => sy(b) - sy(a))[0]; };
    // ---- 감독 기록 (data/match_coaches.csv: 연맹 경기 페이지의 감독 행. 징계 대행 병합 후 eff_*) ----
    const coachOf = new Map();
    (coaches || []).forEach(r => coachOf.set(r.match_id + '|' + r.team, { id: r.eff_id || r.coach_id, name: r.eff_name || r.name }));
    const MG_KINDS = [['win', '연승', r => r.f > r.a, '이기면', n => n + '연승'], ['unbeaten', '연속 무패', r => r.f >= r.a, '지지 않으면', n => n + '경기 연속 무패'], ['loss', '연패', r => r.f < r.a, '지면', n => n + '연패']];
    const mgClub = new Map(), mgAll = new Map(), mgCur = new Map(), mgBest = { club: new Map(), all: {} }, mgFirst = new Map();
    const bumpW = (map, k, r) => { let o = map.get(k); if (!o) map.set(k, o = { w: 0, d: 0, l: 0, n: 0 }); o.n++; r.f > r.a ? o.w++ : r.f === r.a ? o.d++ : o.l++; };
    MG_KINDS.forEach(([id]) => { mgBest.all[id] = { n: 0 }; });
    seqOf.forEach((seq, team) => {
      let runs = null;
      seq.forEach(m => {
        const c = coachOf.get(m.match_id + '|' + team), r = sideOf(m, team);
        if (!c) { runs = null; return; }
        bumpW(mgClub, team + '|' + c.id, r); bumpW(mgAll, '|' + c.id, r);
        if (!mgFirst.has(team + '|' + c.id)) mgFirst.set(team + '|' + c.id, m.date);
        if (!mgFirst.has('|' + c.id) || m.date < mgFirst.get('|' + c.id)) mgFirst.set('|' + c.id, m.date);
        if (!runs || runs.id !== c.id) runs = { id: c.id, name: c.name, win: 0, unbeaten: 0, loss: 0, start: { win: m.date, unbeaten: m.date, loss: m.date } };
        MG_KINDS.forEach(([k, , ok]) => {
          if (ok(r)) { if (!runs[k]) runs.start[k] = m.date; runs[k]++;
            const b = mgBest.club.get(team + '|' + k);
            if (!b || runs[k] > b.n) mgBest.club.set(team + '|' + k, { n: runs[k], name: c.name, to: m.date });
            if (runs[k] > mgBest.all[k].n) mgBest.all[k] = { n: runs[k], name: c.name, team, to: m.date };
          } else runs[k] = 0;
        });
        mgCur.set(team, { id: c.id, name: c.name, last: m.date, win: runs.win, unbeaten: runs.unbeaten, loss: runs.loss });
      });
    });
    const MG_WIN = [10, 20, 30, 50, 70, 100, 150, 200, 300], MG_ALLWIN = [50, 100, 150, 200, 250, 300], MG_GAMES = [50, 100, 150, 200, 250, 300, 400, 500];
    function mgrItems(team, fx, clubLevel) {
      const cur = mgCur.get(team), items = [];
      if (!cur || (Date.parse(fx.date) - Date.parse(cur.last)) / 864e5 > 60) return { name: null, items };
      const tag = cur.name + ' 감독';
      const cl = mgClub.get(team + '|' + cur.id) || { w: 0, d: 0, l: 0, n: 0 }, al = mgAll.get('|' + cur.id) || cl;
      const rec = k => { const v = cur[k], n = v + 1; return { v, n }; };
      MG_KINDS.forEach(([k, label, , cond, fmt]) => {
        const { v, n } = rec(k); if (k === 'loss' ? v < 2 : v < 1 && k !== 'win') return;
        const cb = mgBest.club.get(team + '|' + k) || { n: 0 }, ab = mgBest.all[k];
        const st = (b, who) => b.n && n > b.n ? who + ' 감독 ' + label + ' 최다 ' + b.n + (k === 'loss' ? '연패' : '경기') + ' 경신' : b.n && n === b.n ? who + ' 감독 ' + label + ' 최다 ' + b.n + ' 타이' : null;
        const a = st(ab, '역대'), c = clubLevel ? st(cb, '구단') : null;
        if (!a && !c && v < 3) return;
        const unit = k === 'win' ? '연승' : k === 'loss' ? '연패' : '경기 연속 무패';
        items.push({ sev: a ? 0 : c ? 1 : 3, who: tag, text: cond + ' ' + n + unit + (a || c ? ' · ' + [a, c].filter(Boolean).join(' · ') + ' 가능' : ''),
          sub: '현재 ' + v + unit + ' · 구단 감독 최다 ' + (cb.n ? cb.n + ' (' + cb.name + ')' : '—') + ' · 역대 감독 최다 ' + (ab.n ? ab.n + ' (' + ab.name + ' ' + ab.team + ')' : '—') });
      });
      // 이정표: 수집 첫 시즌(2013)부터 보이는 감독은 이전 경력이 빠져 있어 제외
      const reliableClub = (mgFirst.get(team + '|' + cur.id) || '9') > '2013-12-31', reliableAll = (mgFirst.get('|' + cur.id) || '9') > '2013-12-31';
      if (reliableClub) {
        if (MG_WIN.includes(cl.w + 1)) items.push({ sev: 3, who: tag, text: '이기면 구단 통산 ' + (cl.w + 1) + '승', sub: '현재 구단 ' + cl.w + '승 ' + cl.d + '무 ' + cl.l + '패' });
        if (MG_GAMES.includes(cl.n + 1)) items.push({ sev: 3, who: tag, text: '지휘하면 구단 통산 ' + (cl.n + 1) + '번째 경기', sub: '현재 구단 ' + cl.n + '경기' });
      }
      if (reliableAll) {
        if (MG_ALLWIN.includes(al.w + 1)) items.push({ sev: 3, who: tag, text: '이기면 K리그 통산 ' + (al.w + 1) + '승', sub: '현재 통산 ' + al.w + '승 ' + al.d + '무 ' + al.l + '패 (2013년 이후 수집)' });
        if (MG_GAMES.includes(al.n + 1)) items.push({ sev: 3, who: tag, text: '지휘하면 K리그 통산 ' + (al.n + 1) + '번째 경기', sub: '현재 통산 ' + al.n + '경기 (2013년 이후 수집)' });
      }
      items.sort((a, b) => a.sev - b.sev);
      return { name: cur.name, record: cl, items };
    }
    const out = [];
    // 이번 시즌 경기가 거의 수집되지 않은 구단(예: 2026 K1 대전 외 팀)은 연속·이정표 계산이 틀리므로 건너뛴다
    const cntTS = new Map(), lastLg = new Map();
    played.forEach(m => [m.home_team, m.away_team].forEach(t => {
      const k = t + '|' + m.season; cntTS.set(k, (cntTS.get(k) || 0) + 1);
      if (!lastLg.has(k) || lastLg.get(k).d < m.date) lastLg.set(k, { d: m.date, l: m.league });
    }));
    const grpMax = new Map();
    cntTS.forEach((n, k) => { const g = k.split('|')[1] + '|' + lastLg.get(k).l; grpMax.set(g, Math.max(grpMax.get(g) || 0, n)); });
    const isPartial = (fx, team) => {
      const season = String(+fx.date.slice(0, 4)), k = team + '|' + season, n = cntTS.get(k) || 0;
      return n < 0.8 * (grpMax.get(season + '|' + (lastLg.has(k) ? lastLg.get(k).l : fx.league)) || 0) || n === 0;
    };
    const year = d => +d.slice(0, 4);
    fixtures.filter(fx => fx.date >= today && !played.some(m => m.date === fx.date && m.home_team === fx.home_team && m.away_team === fx.away_team))
      .sort((a, b) => (a.date + a.time < b.date + b.time ? -1 : 1)).forEach(fx => {
        const sides = [fx.home_team, fx.away_team].map(team => {
          if (isPartial(fx, team)) return { team, partial: true, teamItems: [], items: [] };
          const seq = (seqOf.get(team) || []).filter(m => m.date < fx.date);
          const teamItems = [], items = [];
          const clubLevel = new Set((seqOf.get(team) || []).map(m => m.season)).size >= CLUB_MIN_SEASONS;   // 역사가 짧은 구단은 구단 기록 비교를 생략
          const add = (arr, sev, who, text, sub) => arr.push({ sev, who, text, sub });
          // 팀 기록
          if (seq.length) TEAM_STREAKS.forEach(([id, label, ok, cond, fmt]) => {
            const r = runsOf(seq, m => ok(sideOf(m, team))), n = r.cur + 1;
            if (!r.cur && id !== 'win') return;
            const cb = teamBest.club.get(team + '|' + id), ab = teamBest.all[id];
            const status = (rec, who) => rec.n && n > rec.n ? who + ' 기록 ' + rec.n + '경기 경신' : rec.n && n === rec.n ? who + ' 기록 ' + rec.n + '경기 타이' : null;
            const a = status(ab, '역대'), c = clubLevel ? status(cb, '구단') : null;
            if (!a && !c && r.cur < 3) return;
            const sev = a ? 0 : c ? 1 : 3;
            add(teamItems, sev, null, cond + ' ' + fmt(n) + (a || c ? ' · ' + [a, c].filter(Boolean).join(' · ') + ' 가능' : ''),
              '현재 ' + fmt(r.cur) + ' 진행 중 · 구단 최다 ' + (cb.n ? cb.n + '경기(' + cb.to.slice(0, 7) + ' 종료)' : '—') + ' · 역대 최다 ' + (ab.n ? ab.n + '경기 ' + ab.team : '—'));
          });
          // 후보: 직전 RECENT 경기 출전 선수
          const pool = new Map();
          seq.slice(-RECENT).filter(m => (Date.parse(fx.date) - Date.parse(m.date)) / 864e5 <= 45).forEach(m => evs(m).forEach(e => {
            if (e.team === team && (e.type === 'START' || e.type === 'SUB_IN')) pool.set(keyOf(e.player_id), e.player_id);
          }));
          // 벤치에만 있었던 선수(최근 45일 엔트리, 미출전): 경기 출전이 적은 고령 베테랑·유망주 포함. 한 번도 출전한 적 없는 선수는 생년월일이 없어 제외
          (benchOf.get(team) || []).filter(b => b.date < fx.date && (Date.parse(fx.date) - Date.parse(b.date)) / 864e5 <= 45).forEach(b => {
            const pid = pidOfK(b.kid, team); if (pid && !pool.has(keyOf(pid))) pool.set(keyOf(pid), pid);
          });
          const season = year(fx.date);
          pool.forEach((pid, key) => {
            const p = P(pid); if (!p) return;
            const who = p.name, isGK = p.position === 'GK';   // 골키퍼는 득점 관련 기록을 제외
            // 나이 기록
            const age = p.birth_date ? R.ageAt(p.birth_date, fx.date) : null;
            if (age) AGE_KINDS.forEach(([kind, what, dir]) => {
              if (isGK && what === '득점') return;
              const asc = dir === '최연소', act = what === '득점' ? '득점할 경우' : what === '도움' ? '도움을 기록할 경우' : '출전할 경우';
              const A = ageRank(baseAll[kind], key, age, asc), C = clubLevel ? ageRank(clubAge(team)[kind], key, age, asc, CLUB_TOP) : null;
              if (!A && !C) return;
              const part = (lv, x) => lv + ' ' + dir + ' ' + (x.rank === 1 ? '' : x.rank + '위 ') + what + ' 기록 경신';
              const top = A || C, holder = top.holder;
              add(items, A && A.rank === 1 ? 0 : C && C.rank === 1 ? 1 : 2, who, act + ' ' + [A && part('역대', A), C && part('구단', C)].filter(Boolean).join(' · ') + ' 가능',
                ageText(age) + (holder ? ' · 현재 ' + top.rank + '위 ' + (P(holder.pid) ? P(holder.pid).name : '') + ' ' + ageText(holder.a) : ''));
            });
            // 시즌 최다 득점·도움
            [['goals', '득점', '득점하면'], ['assists', '도움', '도움을 기록하면']].forEach(([f, what, cond]) => {
              if (isGK && f === 'goals') return;
              const cur = (seasonTot.get(team + '|' + season + '|' + key) || {})[f] || 0, n = cur + 1;
              const cb = seasonBest.club.get(team + '|' + f), ab = seasonBest.all[f];
              const st = (rec, lv) => rec && rec.n && n > rec.n ? lv + ' 한 시즌 최다 ' + what + ' 기록 경신' : rec && rec.n && n === rec.n ? lv + ' 한 시즌 최다 ' + what + ' 기록 타이' : null;
              const a = st(ab, '역대'), c = clubLevel ? st(cb, '구단') : null;
              if (!a && !c) return;
              add(items, a ? 0 : 1, who, cond + ' 올 시즌 ' + n + (f === 'goals' ? '골' : '도움') + ' · ' + [a, c].filter(Boolean).join(' · ') + ' 가능',
                '현재 올 시즌 ' + cur + (f === 'goals' ? '골' : '도움') + ' · 구단 기록 ' + (cb ? cb.n + ' ' + nm(cb.key) + '(' + cb.season + ')' : '—'));
            });
            // 연속 득점 / GK 연속 무실점
            [['score', '득점', '득점할 경우', n => n + '경기 연속 득점'], ['gk', '무실점', '무실점으로 막을 경우', n => n + '경기 연속 무실점']].forEach(([kind, what, cond, fmt]) => {
              if (isGK && kind === 'score') return;
              const cur = curStreak[kind].get(team + '|' + key) || 0;
              // 직전 경기가 이 선수의 마지막 팀 경기여야 연속이 이어진다 (이어서 세는 값 = 현재 진행 중인 연속)
              const lastM = seq[seq.length - 1]; if (!lastM) return;
              const n = cur + 1, cb = plBest[kind].club.get(team), ab = plBest[kind].all;
              const st = (rec, lv) => rec && rec.n && n > rec.n ? lv + ' 연속 ' + what + ' 기록 경신' : rec && rec.n && n === rec.n ? lv + ' 연속 ' + what + ' 기록 타이' : null;
              const a = st(ab, '역대'), c = clubLevel ? st(cb, '구단') : null;
              if (!a && !c && cur < 2) return;
              add(items, a ? 0 : c ? 1 : 3, who, cond + ' ' + fmt(n) + ((a || c) ? ' · ' + [a, c].filter(Boolean).join(' · ') + ' 가능' : ''),
                '현재 ' + fmt(cur) + ' · 구단 최다 ' + (cb ? cb.n + '경기 ' + nm(cb.key) : '—') + ' · 역대 최다 ' + (ab.n ? ab.n + '경기 ' + nm(ab.key) + '(' + ab.team + ')' : '—'));
            });
            // 이정표 (구단 통산 / 수집 기록 통산). 2013년 이전 기록이 있을 수 있는 선수는 제외
            const fsAll = firstSeason.get(key), early = fsAll === R.MODERN_FROM && p.birth_date && R.ageAt(p.birth_date, R.MODERN_FROM + '-03-01') && R.ageAt(p.birth_date, R.MODERN_FROM + '-03-01').years >= 22;
            if (!early) [['goals', GOAL_MS, '득점하면', n => n + '번째 골'], ['assists', AST_MS, '도움을 기록하면', n => n + '번째 도움'], ['apps', APP_MS, '출전하면', n => n + '경기 출장']].forEach(([f, ms, cond, fmt]) => {
              if (isGK && f === 'goals') return;
              const club = (career.get(team + '|' + key) || {})[f] || 0, all = (career.get('|' + key) || {})[f] || 0;
              const parts = [];
              if (ms.includes(club + 1)) parts.push('구단 통산 ' + fmt(club + 1));
              if (all !== club && ms.includes(all + 1)) parts.push('통산(수집 기록) ' + fmt(all + 1));
              if (parts.length) add(items, 3, who, cond + ' ' + parts.join(' · '), '현재 구단 ' + club + (f === 'apps' ? '경기' : f === 'goals' ? '골' : '도움') + (all !== club ? ' · 통산 ' + all : ''));
            });
          });
          items.sort((a, b) => a.sev - b.sev || a.who.localeCompare(b.who, 'ko'));
          teamItems.sort((a, b) => a.sev - b.sev);
          return { team, teamItems, items, mgr: mgrItems(team, fx, clubLevel) };
        });
        out.push({ fixture: fx, sides });
      });
    return out;
  }
  return { compute };
});
