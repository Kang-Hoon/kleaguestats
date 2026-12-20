(function () {
  'use strict';
  const R = window.Records;
  const app = document.getElementById('app');
  const LEAGUES = R.LEAGUE_ORDER;
  const LEAGUE_COLOR = { 'K리그1': '#E4572E', 'K리그2': '#4C956C', '플레이오프': '#8E6BBF', '리그컵': '#B7794A', '코리아컵': '#D9A441', 'K3리그': '#4D80E4', 'K4리그': '#B98CCB', 'WK리그': '#E0B354' };
  const TAB_GROUPS = [['unusual', '특이 기록'], ['player', '선수 통산'], ['match', '경기 기록']];
  const SHOW_ROWS = 8;
  // 리그별 정규 경기 수(팀당). 아는 리그만 적고, 모르면 데이터에 있는 경기 수를 그대로 씀
  const LEAGUE_GAMES = { 'K리그1': 38, 'K3리그': 26 };
  const SEASON_GAMES = { 'K리그1:2020': 27 };   // 시즌마다 경기 수가 다른 경우(2020은 코로나로 27경기)
  const gamesOf = (lg, season) => SEASON_GAMES[lg + ':' + season] || LEAGUE_GAMES[lg] || 0;
  let model = null;
  let fixtures = [], bench = [], coaches = [];   // data/fixtures.csv: 앞으로 열릴 경기(기록 도전 계산용)
  let teamList = [];   // data/teams.csv (없으면 경기 데이터의 팀만 사용)
  let mode = 'real';

  const esc = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));

  // ---------- 데이터 불러오기 ----------
  async function fetchCSV(path) {
    const r = await fetch(path, { cache: 'no-cache' });
    if (!r.ok) throw new Error(path + ' → ' + r.status);
    return R.parseCSV(await r.text());
  }
  async function loadSet(base) {
    // 실제 데이터는 source 열을 뺀 가벼운 events_app.csv 를 읽는다(폰 브라우저 메모리 절약). 없으면 events.csv.
    const evFile = base === 'data/' ? fetchCSV(base + 'events_app.csv').catch(() => fetchCSV(base + 'events.csv')) : fetchCSV(base + 'events.csv');
    const [matches, roster, events] = await Promise.all([fetchCSV(base + 'matches.csv'), fetchCSV(base + 'roster.csv'), evFile]);
    return { matches, roster, events };
  }
  async function init() {
    const force = new URLSearchParams(location.search).get('data');
    try {
      let raw = null;
      if (force !== 'sample') { raw = await loadSet('data/'); mode = 'real'; }
      if (force === 'sample' || (force !== 'real' && raw.matches.length === 0)) { raw = await loadSet('data/sample/'); mode = 'sample'; }
      model = R.buildModel(raw);
      try { teamList = mode === 'real' ? await fetchCSV('data/teams.csv') : []; } catch (e) { teamList = []; }
      try { coaches = mode === 'real' ? await fetchCSV('data/match_coaches.csv') : []; } catch (e) { coaches = []; }
      try { (await fetchCSV('data/team_history.csv')).forEach(r => { teamHist[r.team_code] = r.history; }); } catch (e) { teamHist = {}; }
      try { bench = mode === 'real' ? await fetchCSV('data/bench.csv') : []; } catch (e) { bench = []; }
      try { fixtures = mode === 'real' ? await fetchCSV('data/fixtures.csv') : []; } catch (e) { fixtures = []; }
    } catch (err) {
      app.innerHTML = '<div class="fatal"><b>데이터 파일을 읽지 못했어요.</b><br>' +
        'index.html을 더블클릭해서 열면 브라우저가 파일 읽기를 막아요. 이 폴더에서 <code>python3 -m http.server 8000</code> 을 실행하고 ' +
        '<code>http://localhost:8000</code> 으로 열어주세요.<br><small>' + esc(err.message) + '</small></div>';
      return;
    }
    window.addEventListener('hashchange', route);
    route();
  }

  // ---------- 라우팅 ----------
  function parseHash() {
    const h = location.hash.replace(/^#/, '') || '/';
    const [path, qs] = h.split('?');
    return { path, params: new URLSearchParams(qs || '') };
  }
  function href(base, params) {
    const u = new URLSearchParams();
    Object.keys(params || {}).forEach(k => { if (params[k] && params[k] !== 'all') u.set(k, params[k]); });
    const s = u.toString();
    return '#' + base + (s ? '?' + s : '');
  }
  // ---- 감독 ----
  let mgrCache = null;
  const mgr = () => mgrCache || (mgrCache = Managers.build(model, coaches));
  const pctText = t => t.n ? (t.pct * 100).toFixed(1) + '%' : '—';
  const yr = d => d ? d.slice(0, 4) : '';
  const span = t => yr(t.first) === yr(t.last) ? yr(t.first) : yr(t.first) + '~' + yr(t.last);
  const coachLink = (cid, name) => '<a class="plink" href="' + href('/coach/' + cid, {}) + '">' + esc(name) + '</a>';
  const wdlText = t => t.n + '경기 ' + t.w + '승 ' + t.d + '무 ' + t.l + '패';
  const NOTE_MGR = '연맹 경기 페이지의 경기별 감독 기록 기준(2013년 이후 K리그1·2·플레이오프). 징계 등으로 3경기 이하 다른 사람이 지휘한 경기는 원래 감독 경기로 셉니다. 감독 정보가 빈 경기는 집계하지 않고 연승·연패를 끊어요.';
  function managersSection(team, season, lg) {
    if (!coaches.length) return '';
    const rows = mgr().teamTable(team, { season, league: lg });
    if (!rows.length) return '';
    return '<details class="rec" open><summary><h3>역대 감독 기록</h3></summary><div class="scroll"><table class="ptable mtable"><thead><tr><th class="nm">감독</th><th>재임</th><th>경기</th><th>승</th><th>무</th><th>패</th><th>승률</th><th>최다 연승</th><th>최다 연패</th></tr></thead><tbody>' +
      rows.slice().reverse().map(r => '<tr><td class="nm">' + coachLink(r.cid, r.name) + '<small>통산 ' + wdlText(r.total) + '</small></td><td>' + span(r.club) + '</td><td>' + r.club.n + '</td><td>' + r.club.w + '</td><td>' + r.club.d + '</td><td>' + r.club.l + '</td><td>' + pctText(r.club) + '</td><td>' + r.club.bw + '</td><td>' + r.club.bl + '</td></tr>').join('') +
      '</tbody></table></div><p class="meta">' + NOTE_MGR + ' 감독 이름을 누르면 구단별·시즌별 기록이 나와요.</p></details>';
  }
  function viewCoach(cid) {
    const c = coaches.length ? mgr().coach(cid) : null;
    if (!c) return '<a class="crumb" href="#/teams">← 구단 목록</a><h1>찾을 수 없는 감독이에요</h1><p class="lead">감독 기록이 데이터에 없어요.</p>';
    const T = c.total, tr = (label, t, extra) => '<tr><td class="nm">' + label + '</td><td>' + (extra || span(t)) + '</td><td>' + t.n + '</td><td>' + t.w + '</td><td>' + t.d + '</td><td>' + t.l + '</td><td>' + pctText(t) + '</td><td>' + t.bw + '</td><td>' + t.bu + '</td><td>' + t.bl + '</td></tr>';
    const head = '<thead><tr><th class="nm">구분</th><th>기간</th><th>경기</th><th>승</th><th>무</th><th>패</th><th>승률</th><th>연승</th><th>무패</th><th>연패</th></tr></thead>';
    return '<a class="crumb" href="' + href('/team/' + encodeURIComponent(c.clubs[c.clubs.length - 1].team), {}) + '">← ' + esc(c.clubs[c.clubs.length - 1].team) + '</a><h1>' + esc(c.name) + ' 감독</h1>' +
      '<p class="lead">K리그 통산 ' + wdlText(T) + ' · 승률 ' + pctText(T) + ' · 득점 ' + T.gf + ' 실점 ' + T.ga + '</p>' +
      '<details class="rec" open><summary><h3>구단별 · 통산</h3></summary><div class="scroll"><table class="ptable mtable">' + head + '<tbody>' +
      c.clubs.map(x => tr('<a class="plink" href="' + href('/team/' + encodeURIComponent(x.team), {}) + '">' + esc(x.team) + '</a>', x.t)).join('') + tr('<b>통산</b>', T) +
      '</tbody></table></div></details>' +
      '<details class="rec"><summary><h3>시즌별</h3></summary><div class="scroll"><table class="ptable mtable">' + head.replace('구분', '시즌 · 구단').replace('<th>기간</th>', '<th>리그</th>') + '<tbody>' +
      c.seasons.map(x => tr(x.season + ' ' + esc(x.team), x.t, esc(x.league))).join('') + '</tbody></table></div></details>' +
      '<p class="meta">' + NOTE_MGR + ' 연승·무패·연패는 같은 구단에서 이어진 경기 기준의 최고 기록이에요.</p>';
  }
  function route() {
    const { path, params } = parseHash();
    let nav = 'home', html;
    if (path === '/records') { nav = 'records'; html = viewRecords(params); }
    else if (path === '/players') { nav = 'players'; html = viewPlayers(params); }
    else if (path === '/career') { nav = 'records'; html = viewCareer(params); }
    else if (path === '/teams') { nav = 'teams'; html = viewTeams(params); }
    else if (path.indexOf('/team/') === 0) { nav = 'teams'; html = viewTeam(decodeURIComponent(path.slice(6)), params); }
    else if (path.indexOf('/coach/') === 0) { nav = 'teams'; html = viewCoach(decodeURIComponent(path.slice(7))); }
    else if (path === '/data') { nav = 'data'; html = viewData(); }
    else if (path === '/settings') { nav = ''; html = viewSettings(); }
    else html = viewHome(params);
    app.innerHTML = (mode === 'sample' ? sampleBanner() : '') + html;
    document.querySelectorAll('#tabs a').forEach(a => {
      if (a.dataset.nav === nav) a.setAttribute('aria-current', 'page'); else a.removeAttribute('aria-current');
    });
    window.scrollTo(0, 0);
    if (document.getElementById('chbox')) setTimeout(fillChallenges, 30);
  }
  // 엠블럼 이미지가 없으면(404) 자리를 비움
  app.addEventListener('error', e => { const i = e.target; if (i && i.tagName === 'IMG' && i.closest('.emb')) i.closest('.emb').remove(); }, true);
  app.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-fold]'); if (!b) return;
    app.querySelectorAll('details.rec').forEach(d => { d.open = b.dataset.fold === 'open'; });
  });
  app.addEventListener('change', e => {
    const sel = e.target.closest('select[data-param]');
    if (!sel) return;
    const { path, params } = parseHash();
    const next = {};
    params.forEach((v, k) => { next[k] = v; });
    next[sel.dataset.param] = sel.value;
    location.hash = href(path, next);
  });

  // ---------- 설정 ----------
  const THEMES = [['system', '시스템 설정 따르기', '기기의 라이트·다크 설정을 따라가요'], ['light', '라이트', ''], ['dark', '다크', '']];
  function viewSettings() {
    const cur = window.gcTheme ? window.gcTheme.get() : 'system';
    return '<h1>설정</h1>' +
      '<section class="setgroup"><h2>화면 모드</h2><p class="hint">눈이 편한 쪽으로 골라 주세요. 이 기기에 저장돼요.</p><div class="opts">' +
      THEMES.map(t => '<button type="button" class="opt" data-theme-set="' + t[0] + '" aria-pressed="' + (cur === t[0]) + '"><span>' + t[1] +
        (t[2] ? '<br><small>' + t[2] + '</small>' : '') + '</span></button>').join('') + '</div></section>' +
      '<section class="setgroup"><h2>언어</h2><p class="hint">다른 언어는 준비 중이에요.</p><div class="opts">' +
      '<button type="button" class="opt" aria-pressed="true"><span>한국어</span></button>' +
      '<button type="button" class="opt" disabled aria-pressed="false"><span>English<br><small>준비 중</small></span></button>' +
      '</div></section>';
  }
  app.addEventListener('click', e => {
    const b = e.target.closest && e.target.closest('[data-theme-set]'); if (!b || !window.gcTheme) return;
    window.gcTheme.set(b.dataset.themeSet);
    app.querySelectorAll('[data-theme-set]').forEach(x => x.setAttribute('aria-pressed', String(x === b)));
  });

  // ---------- 조각 ----------
  function sampleBanner() {
    return '<div class="banner"><b>가상의 샘플 데이터예요.</b> 실제 팀·선수·기록이 아니에요. ' +
      '<a href="#/data">내 데이터 넣는 방법</a></div>';
  }
  function leagueChips(base, current, extra) {
    const present = model.meta.leagues;
    const chip = (label, value, color) => {
      const on = (current || 'all') === value;
      const off = value !== 'all' && present.indexOf(value) < 0;
      return '<a class="chip' + (off ? ' off' : '') + '" style="--c:' + color + '" ' +
        (on ? 'aria-current="true" ' : '') + (off ? 'aria-disabled="true" tabindex="-1" ' : '') +
        'href="' + href(base, Object.assign({}, extra, { league: value })) + '"><i></i>' + esc(label) + (off ? ' · 준비 중' : '') + '</a>';
    };
    // 데이터가 있는 리그를 앞에, 준비 중인 리그를 뒤에 둔다
    const known = LEAGUES.slice().sort((a, b) => (present.indexOf(a) < 0) - (present.indexOf(b) < 0));
    let s = chip('전체', 'all', 'var(--chalk)');
    known.forEach(l => { s += chip(l, l, LEAGUE_COLOR[l]); });
    present.filter(l => LEAGUES.indexOf(l) < 0).forEach(l => { s += chip(l, l, 'var(--muted)'); });
    return '<div class="chips">' + s + '</div>';
  }
  function seasonSelect(current, list) {
    const ss = list || model.meta.seasons;
    const opts = ['<option value="all">통산 (전체 시즌)</option>']
      .concat(ss.some(s => s < R.MODERN_FROM) && ss.some(s => s >= R.MODERN_FROM) ? ['<option value="modern"' + (current === 'modern' ? ' selected' : '') + '>승강제 이후 (' + R.MODERN_FROM + '~)</option>'] : [])
      .concat(ss.map(s => '<option value="' + s + '"' + (String(s) === String(current) ? ' selected' : '') + '>' + s + ' 시즌' + (s < R.MODERN_FROM ? ' (승강제 이전)' : '') + '</option>'));
    return '<div class="filters"><label class="sel">시즌 <select data-param="season">' + opts.join('') + '</select></label></div>';
  }
  function srcHTML(s) {
    if (!s) return '<span class="src">출처 —</span>';
    if (/^https?:\/\//i.test(s)) return '<span class="src">출처 <a href="' + esc(s) + '" target="_blank" rel="noopener noreferrer">링크</a></span>';
    return '<span class="src">출처 ' + esc(s) + '</span>';
  }
  const SHOW_TOP = 5, SHOW_MORE = 10;   // 기본 5위까지, 더보기를 누르면 10위까지
  function rowHTML(r, hideTeam) {
    return '<li' + (r.rank === 1 ? ' class="first"' : '') + '><span class="rk">' + r.rank + '</span>' +
      '<div class="who2"><b>' + esc(r.name) + '</b>' +
      (r.team && !hideTeam ? '<span class="team">' + esc(r.team) + '</span>' : '') +
      (r.sub ? '<span class="sub">' + esc(r.sub) + '</span>' : '') +
      (r.source !== undefined ? srcHTML(r.source) : '') + '</div>' +
      '<div class="val">' + esc(r.value) + '</div></li>';
  }
  function listHTML(l, hideTeam) {
    let h = '<details class="rec" open><summary><h3>' + esc(l.title) + '</h3></summary>';
    if (!l.rows.length) {
      h += '<p class="empty">' + esc(l.empty) + '</p>';
    } else {
      // 공동 순위가 많아도 화면이 길어지지 않도록 줄 수에 상한을 둔다
      const top = l.rows.filter(r => r.rank <= SHOW_TOP).slice(0, SHOW_ROWS);
      const more = l.rows.filter(r => r.rank <= SHOW_MORE).slice(0, 20).slice(top.length);
      h += '<ol>' + top.map(r => rowHTML(r, hideTeam)).join('') + '</ol>';
      if (more.length) {
        const hidden = l.rows.length - top.length - more.length;
        h += '<details class="morebox"><summary><span class="closed">더보기 (' + more[0].rank + '~' + more[more.length - 1].rank + '위)</span><span class="opened">접기</span></summary>' +
          '<ol>' + more.map(r => rowHTML(r, hideTeam)).join('') + '</ol>' +
          (hidden > 0 ? '<p class="more">공동 순위 ' + hidden + '건 더 있어요</p>' : '') + '</details>';
      } else if (l.rows.length > top.length) {
        h += '<p class="more">공동 순위 ' + (l.rows.length - top.length) + '건 더 있어요</p>';
      }
    }
    if (l.excluded) h += '<p class="note">생년월일이 없는 ' + l.excluded + '명은 이 기록에서 제외했어요</p>';
    return h + '</details>';
  }
  // 기록 목록 위의 "모두 접기/펼치기" 단추
  const foldBar = () => '<div class="foldbar"><button type="button" data-fold="close">모두 접기</button><button type="button" data-fold="open">모두 펼치기</button></div>';
  function tabs(base, params, current) {
    return '<nav class="seg" aria-label="기록 종류">' + TAB_GROUPS.map(([k, label]) =>
      '<a href="' + href(base, Object.assign({}, params, { tab: k })) + '"' + (k === current ? ' aria-current="true"' : '') + '>' + label + '</a>').join('') + '</nav>';
  }
  function currentTab(p) {
    const t = p.get('tab');
    return TAB_GROUPS.some(g => g[0] === t) ? t : 'unusual';
  }
  function seasonOf(p) {
    const s = p.get('season');
    return s === 'modern' ? 'modern' : s && s !== 'all' ? Number(s) : 'all';
  }
  function wdl(team, season, lg) {
    let w = 0, d = 0, l = 0, gf = 0, ga = 0, n = 0;
    model.matches.forEach(m => {
      if ((m.home_team !== team && m.away_team !== team) || !R.seasonIn(season, m.season) || (lg && lg !== 'all' && m.league !== lg)) return;
      if (m.home_score === null || m.away_score === null) return;
      const mine = m.home_team === team ? m.home_score : m.away_score;
      const their = m.home_team === team ? m.away_score : m.home_score;
      n++; gf += mine; ga += their;
      if (mine > their) w++; else if (mine === their) d++; else l++;
    });
    return { w, d, l, gf, ga, n };
  }

  // ---------- 화면 ----------
  function plate(label, list) {
    const r = list.rows[0];
    if (!r) {
      return '<div class="plate blank"><p class="what">' + esc(label) + '</p><div class="age"><span class="big">—</span></div>' +
        '<p class="none">' + esc(model.counts.matches === 0 ? 'data/ 폴더의 CSV에 경기·선수·이벤트를 넣으면 여기에 나와요' : list.empty) + '</p></div>';
    }
    const m = /만 (\d+)세 (\d+)일/.exec(r.value);
    return '<div class="plate"><p class="what">' + esc(label) + '</p>' +
      '<div class="age"><span class="big">' + (m ? m[1] : esc(r.value)) + '</span><span class="unit">' + (m ? '세 ' + m[2] + '일' : '') + '</span></div>' +
      '<p class="who">' + esc(r.name) + '</p>' +
      '<p class="meta">' + esc(r.team) + ' · ' + esc(r.sub) + '</p>' +
      (r.source !== undefined ? '<p class="meta">' + srcHTML(r.source) + '</p>' : '') + '</div>';
  }
  // ---------- 기록 도전 (다가오는 경기) ----------
  const WD = ['일', '월', '화', '수', '목', '금', '토'];
  const todayKST = () => new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Seoul' });
  const hasUpcoming = lg => mode === 'real' && fixtures.some(f => f.date >= todayKST() && (!lg || lg === 'all' || f.league === lg));
  const itemHTML = it => '<li class="s' + Math.min(it.sev, 3) + '">' + (it.who ? '<b>' + esc(it.who) + '</b>' + (/감독$/.test(it.who) ? ' ' : ' 선수가 ') : '') + esc(it.text) + (it.sub ? '<small>' + esc(it.sub) + '</small>' : '') + '</li>';
  function sideHTML(sd) {
    const hi = sd.items.filter(i => i.sev <= 1), lo = sd.items.filter(i => i.sev > 1);
    const shown = hi.concat(lo.slice(0, Math.max(0, 6 - hi.length))), rest = lo.slice(Math.max(0, 6 - hi.length));
    let h = '<h4>' + esc(sd.team) + '</h4>';
    if (sd.partial && /패자/.test(sd.team)) return h + '<p class="none">12/5 플레이오프 결과로 상대가 정해져요.</p>';
    if (sd.partial) return h + '<p class="none">이번 시즌 경기 기록이 아직 수집되지 않아 계산하지 않았어요. 시즌 종료 후 한꺼번에 수집하면 채워져요.</p>';
    if (sd.mgr && sd.mgr.name) { const r = sd.mgr.record; h += '<p class="grp">감독 기록 · ' + esc(sd.mgr.name) + ' 감독 (구단 ' + r.n + '경기 ' + r.w + '승 ' + r.d + '무 ' + r.l + '패)</p>' + (sd.mgr.items.length ? '<ul>' + sd.mgr.items.map(itemHTML).join('') + '</ul>' : '<p class="none">도전할 만한 감독 기록이 없어요</p>'); }
    if (sd.teamItems.length) h += '<p class="grp">팀 기록</p><ul>' + sd.teamItems.map(itemHTML).join('') + '</ul>';
    if (shown.length) h += '<p class="grp">선수 기록</p><ul>' + shown.map(itemHTML).join('') + '</ul>';
    if (rest.length) h += '<details class="morebox"><summary><span class="closed">선수 기록 더보기 (' + rest.length + '건)</span><span class="opened">접기</span></summary><ul>' + rest.map(itemHTML).join('') + '</ul></details>';
    if (!sd.teamItems.length && !sd.items.length && !(sd.mgr && sd.mgr.name)) h += '<p class="none">도전할 만한 기록이 없어요</p>';
    return h;
  }
  function challengeHTML(lg) {
    const list = Challenges.compute(model, fixtures, todayKST(), bench, coaches).filter(o => !lg || lg === 'all' || o.fixture.league === lg);
    if (!list.length) return '';
    const cards = list.map(o => {
      const fx = o.fixture, d = new Date(fx.date + 'T00:00:00+09:00');
      const n = o.sides.reduce((t, sd) => t + sd.teamItems.length + sd.items.length + (sd.mgr ? sd.mgr.items.length : 0), 0), allPartial = o.sides.every(sd => sd.partial);
      return '<details class="chcard"><summary><span class="when">' + (d.getMonth() + 1) + '/' + d.getDate() + '(' + WD[d.getDay()] + ') ' + esc(fx.time) + ' · ' + esc(fx.round) + '</span>' +
        '<span class="vs">' + esc(fx.home_team) + ' <em>vs</em> ' + esc(fx.away_team) + '</span>' +
        '<span class="cnt">' + (allPartial ? '기록 수집 전' : n ? '기록 도전 ' + n + '건' : '도전 가능한 기록 없음') + '</span></summary>' + o.sides.map(sideHTML).join('') +
        (fx.source ? '<p class="meta">일정 ' + srcHTML(fx.source) + '</p>' : '') + '</details>';
    }).join('');
    return '<h2 class="chtitle">다가오는 경기 · 기록 도전</h2>' + cards +
      '<p class="chnote">감독 기록은 연맹 경기 페이지의 경기별 감독 기록을 따르며, 징계 등으로 3경기 이하 다른 사람이 지휘한 경기는 원래 감독 경기로 셉니다. 후보는 각 팀이 직전 5경기에서 출전했거나 최근 45일 안에 벤치 명단에 있었던 선수예요(한 번도 출전한 적 없는 선수는 제외). 라인업·부상은 반영하지 않으니 "~하면"으로만 읽어 주세요. ' +
      '기록은 수집된 경기(2013년 이후 K리그1·2·플레이오프, 2026 K3) 기준이고, 연속 기록은 상세 기록이 없는 경기에서 끊겨요. ' +
      '구단 기록 비교는 3시즌 이상 수집된 구단만 해요.</p>';
  }
  // 계산이 무거워서 화면을 먼저 그린 뒤 채운다
  function fillChallenges() {
    const box = document.getElementById('chbox'); if (!box) return;
    let h = ''; try { h = challengeHTML(box.dataset.lg); } catch (e) { console.error(e); }
    box.innerHTML = h || box.dataset.fallback || '';
  }
  function viewHome(p) {
    const league = p.get('league') || 'all';
    const q = R.query(model, { league });
    const L = id => q.lists.find(l => l.id === id);
    const s = q.summary;
    const plates = '<div class="plates">' + plate('최연소 득점', L('young_goal')) + plate('최고령 득점', L('old_goal')) + '</div>';
    return '<h1>K3·K4부터 프로리그까지,<br>구단의 기록을 한곳에</h1>' +
      '<p class="lead">최연소·최고령 득점 같은 특이 기록까지 경기 단위 데이터로 계산해요.</p>' +
      leagueChips('/', league) +
      (hasUpcoming(league) ? '<div id="chbox" data-lg="' + esc(league) + '" data-fallback="' + esc(plates) + '"><p class="chnote">기록 도전을 계산하고 있어요…</p></div>' : plates) +
      '<ul class="glance">' +
      [['경기', s.matches], ['골', s.goals], ['구단', s.teams], ['선수', s.players]].map(x =>
        '<li><span class="n">' + x[1].toLocaleString('ko-KR') + '</span><span class="l">' + x[0] + '</span></li>').join('') + '</ul>' +
      '<div class="links">' +
      '<a class="link" href="' + href('/records', { league }) + '"><span>리그 기록 전체 보기<small>통산·특이·경기 기록</small></span><span>›</span></a>' +
      '<a class="link" href="#/career"><span>역대 통산 (1983~)<small>득점·도움·출장 · 리그컵·슈퍼컵은 따로 · 골키퍼는 별도</small></span><span>›</span></a>' +
      '<a class="link" href="#/teams"><span>구단별 기록실<small>구단을 골라 그 팀의 기록만 보기</small></span><span>›</span></a></div>' +
      '<p class="note">비영리 팬 프로젝트예요. 기록은 한국프로축구연맹 K리그 데이터포털 등에서 가져왔고 출처를 표시해요. 광고·유료 기능 없이 운영하며, 권리자의 삭제·수정 요청이 있으면 바로 따를게요.</p>';
  }
  function viewRecords(p) {
    const league = p.get('league') || 'all';
    const season = seasonOf(p);
    const tab = currentTab(p);
    const q = R.query(model, { league, season });
    const base = { league, season: season === 'all' ? '' : String(season) };
    return '<h1>리그 기록</h1>' +
      '<p class="lead">' + q.summary.matches + '경기 · ' + q.summary.goals + '골 기준</p>' +
      leagueChips('/records', league, { season: base.season, tab }) +
      seasonSelect(season) + tabs('/records', base, tab) +
      q.lists.filter(l => l.group === tab).map(listHTML).join('');
  }
  const COLS = [['apps', '경기'], ['starts', '선발'], ['minutes', '분'], ['goals', '골'], ['assists', '도움'], ['yellow', '경고'], ['red', '퇴장'], ['cleanSheets', '무실점']];
  function viewPlayers(p) {
    const league = p.get('league') || 'all';
    const season = seasonOf(p);
    const team = p.get('team') || '';
    const sort = COLS.some(c => c[0] === p.get('sort')) ? p.get('sort') : 'goals';
    const q = R.query(model, { league, season, team: team || null });
    const base = { league, season: season === 'all' ? '' : String(season), team };
    const rows = q.table.slice().sort((a, b) => b[sort] - a[sort] || b.goals - a.goals || b.apps - a.apps || a.name.localeCompare(b.name, 'ko'));
    const teams = league === 'all'
      ? Array.prototype.concat.apply([], model.meta.leagues.map(l => model.meta.teamsByLeague[l]))
      : (model.meta.teamsByLeague[league] || []);
    const teamSel = '<label class="sel">구단 <select data-param="team"><option value="all">전체</option>' +
      teams.map(t => '<option value="' + esc(t) + '"' + (t === team ? ' selected' : '') + '>' + esc(t) + '</option>').join('') + '</select></label>';
    let h = '<h1>선수 기록</h1><p class="lead">' + q.summary.matches + '경기 기준 · 머리글을 누르면 그 기록순으로 정렬돼요</p>' +
      leagueChips('/players', league, { season: base.season, team, sort }) +
      '<div class="filters">' + teamSel + seasonSelect(season).replace('<div class="filters">', '').replace(/<\/div>$/, '') + '</div>';
    if (!rows.length) return h + '<p class="empty">아직 선수 기록이 없어요 (events.csv에 START / SUB_IN 등을 입력)</p>';
    h += '<div class="scroll"><table class="ptable"><thead><tr><th class="nm">선수</th>' + COLS.map(c =>
      '<th' + (c[0] === sort ? ' class="on" aria-sort="descending"' : '') + '><a href="' + href('/players', Object.assign({}, base, { sort: c[0] })) + '">' + c[1] + '</a></th>').join('') +
      '</tr></thead><tbody>' + rows.map(r =>
      '<tr><td class="nm"><b>' + esc(r.name) + '</b><small>' + esc(r.team || '') + '</small></td>' +
      COLS.map(c => '<td' + (c[0] === sort ? ' class="on"' : '') + '>' + (r[c[0]] || '·') + '</td>').join('') + '</tr>').join('') +
      '</tbody></table></div>' +
      '<p class="note">출전 시간은 교체·퇴장 시각과 추가시간으로 계산해요. 경기 시간은 <a href="#/data">데이터 현황</a>에서 확인할 수 있어요</p>';
    return h;
  }
  function teamsOf(league) {
    // data/teams.csv 가 있으면 그 목록(경기 데이터가 없는 팀은 '준비 중'), 없으면 경기 데이터의 팀
    const inData = new Set(model.meta.teamsByLeague[league] || []);
    const rows = teamList.filter(t => t.league === league).map(t => ({ code: t.team_code, name: t.name, emblem: t.emblem, ready: inData.has(t.name) }));
    inData.forEach(n => { if (!rows.some(r => r.name === n)) rows.push({ code: '', name: n, emblem: '', ready: true }); });
    return rows.sort((a, b) => (b.ready - a.ready) || a.name.localeCompare(b.name, 'ko'));
  }
  function viewTeams(p) {
    const all = LEAGUES.filter(l => !/플레이오프$/.test(l) && teamsOf(l).length);   // 플레이오프는 팀 목록 없이 각 팀 기록실의 칩으로만 보임
    if (!all.length) return '<h1>구단</h1><p class="empty">경기 데이터가 아직 없어요</p>';
    const want = p.get('league');
    const cur = all.indexOf(want) >= 0 ? want : (all.find(l => (model.meta.leagues.indexOf(l) >= 0)) || all[0]);
    const chips = '<div class="chips">' + all.map(l => '<a class="chip" style="--c:' + (LEAGUE_COLOR[l] || 'var(--muted)') + '"' +
      (l === cur ? ' aria-current="true"' : '') + ' href="' + href('/teams', { league: l }) + '"><i></i>' + esc(l) + '</a>').join('') + '</div>';
    const grid = teamsOf(cur).map(t => {
      const emb = t.emblem ? '<span class="emb"><img src="emblems/' + esc(t.emblem) + '" alt="" loading="lazy"></span>' : '';
      if (!t.ready) return '<span class="tbtn off">' + emb + '<b>' + esc(t.name) + '</b><small>준비 중</small></span>';
      const r = wdl(t.name, 'all');
      return '<a class="tbtn" href="' + href('/team/' + encodeURIComponent(t.name), { league: cur }) + '">' + emb + '<b>' + esc(t.name) +
        '</b><small>' + (LEAGUE_GAMES[cur] && r.n < LEAGUE_GAMES[cur] ? r.n + '/' + LEAGUE_GAMES[cur] + '경기 수집됨' : r.n + '경기 · ' + r.w + '승 ' + r.d + '무 ' + r.l + '패') + '</small></a>';
    }).join('');
    return '<h1>구단</h1><p class="lead">리그를 고르고 구단을 누르면 그 팀의 기록실이 열려요.</p>' + chips + '<div class="tgrid">' + grid + '</div>';
  }
  // 팀 기록실 맨 위 요약: 항목별 1위 한 줄씩 (공동 1위는 "외 n명")
  const TEAM_CARDS = [['goals', '최다 득점'], ['assists', '최다 도움'], ['apps', '최다 출장'], ['yellow', '최다 경고'], ['red', '최다 퇴장'],
    ['young_app', '최연소 출장'], ['old_app', '최고령 출장'], ['young_goal', '최연소 득점'], ['old_goal', '최고령 득점'],
    ['young_assist', '최연소 도움'], ['old_assist', '최고령 도움']];
  function teamSummary(q) {
    return '<div class="sumgrid">' + TEAM_CARDS.map(([id, label]) => {
      const l = q.lists.find(x => x.id === id);
      const top = l ? l.rows.filter(r => r.rank === 1) : [];
      const body = top.length
        ? '<b>' + top.slice(0, 3).map(r => esc(r.name)).join(', ') + (top.length > 3 ? '<em> 외 ' + (top.length - 3) + '명</em>' : '') + '</b><span class="v">' + esc(top[0].value) + '</span>'
        : '<b class="none">—</b><span class="v">기록 없음</span>';
      return '<div class="sumcard"><p>' + esc(label) + '</p>' + body + '</div>';
    }).join('') + '</div>';
  }
  // 그 구단이 뛴 리그·시즌 목록 (리그 순서대로, 시즌 오름차순)
  function teamLeagues(team) {
    const by = {};
    model.matches.forEach(m => {
      if (m.home_team !== team && m.away_team !== team) return;
      (by[m.league] = by[m.league] || new Set()).add(m.season);
    });
    const order = l => { const k = LEAGUES.indexOf(l); return k < 0 ? 99 : k; };
    return Object.keys(by).sort((a, b) => order(a) - order(b))
      .map(l => ({ league: l, seasons: Array.from(by[l]).sort((a, b) => a - b) }));
  }
  const seasonRange = ss => ss.length === 1 ? ss[0] + '' : ss[0] + '~' + ss[ss.length - 1] + ' (' + ss.length + '시즌)';
  function coverage(team, season, lg) {
    // 리그·시즌별로 "그 시즌 정규 경기 수"를 더해서 기대 경기 수를 계산 (뛰지 않은 시즌은 세지 않음)
    const seen = {}; let total = 0, withEv = 0, unknown = false;
    model.matches.forEach(m => {
      if ((m.home_team !== team && m.away_team !== team) || !R.seasonIn(season, m.season) || (lg !== 'all' && m.league !== lg)) return;
      total++; seen[m.league + ':' + m.season] = (seen[m.league + ':' + m.season] || 0) + 1;
      if ((model.eventsByMatch.get(m.match_id) || []).length) withEv++;
    });
    let expect = 0;
    Object.keys(seen).forEach(k => {
      const [l, ss] = k.split(':'); const g = gamesOf(l, ss);
      if (g) expect += Math.max(g, seen[k]); else { expect += seen[k]; unknown = true; }
    });
    const lack = expect - withEv;
    const why = total < expect ? '아직 수집하지 못했거나 치르지 않은 경기가 있어' : '득점·출장 기록이 아직 없는 경기가 있어';
    return '<p class="cover' + (lack ? ' warn' : '') + '">기록 반영 경기 ' + withEv + '/' + expect +
      (lack ? ' · ' + lack + '경기는 ' + why + ' 팀 기록이 실제보다 적을 수 있어요' : ' · 모든 경기의 상세 기록이 들어 있어요') + '</p>';
  }
  // 구단이 여러 리그를 뛰었다면 리그별 최다 득점·최다 도움을 따로 보여준다 (공동 1위는 모두 표시)
  function leagueRecords(team, tl, season) {
    const one = (q, id) => {
      const l = q.lists.find(x => x.id === id), top = l ? l.rows.filter(r => r.rank === 1) : [];
      return top.length ? top.slice(0, 3).map(r => esc(r.name)).join(', ') + (top.length > 3 ? ' 외 ' + (top.length - 3) + '명' : '') + ' <i>' + esc(top[0].value) + '</i>' : '<span class="none">기록 없음</span>';
    };
    const rows = tl.map(x => {
      const q = R.query(model, { team, season, league: x.league });
      if (!q.summary.matches) return '';
      return '<div class="lgrec"><p class="lg" style="--c:' + (LEAGUE_COLOR[x.league] || 'var(--chalk)') + '"><i></i>' + esc(x.league) + '</p>' +
        '<p><span>최다 득점</span><b>' + one(q, 'goals') + '</b></p><p><span>최다 도움</span><b>' + one(q, 'assists') + '</b></p></div>';
    }).join('');
    return rows ? '<div class="h2">리그별 최다 득점·도움</div><div class="lgrecs">' + rows + '</div>' : '';
  }
  function historyLine(team) {
    const t = teamList.find(x => x.name === team); const h = t && teamHist[t.team_code];
    return h ? '<p class="hist">' + esc(h) + '</p>' : '';
  }
  function viewTeam(team, p) {
    const known = model.matches.some(m => m.home_team === team || m.away_team === team);
    if (!known) return '<a class="crumb" href="#/teams">← 구단 목록</a><h1>찾을 수 없는 구단이에요</h1><p class="lead">구단 이름이 데이터에 없어요.</p>';
    const tl = teamLeagues(team);
    const want = p.get('league');
    const lg = tl.some(x => x.league === want) ? want : 'all';          // 리그별 보기 (기본: 전체 리그 통산)
    const mySeasons = Array.from(new Set([].concat(...tl.filter(x => lg === 'all' || x.league === lg).map(x => x.seasons)))).sort((a, b) => a - b);
    let season = seasonOf(p); if (season !== 'all' && season !== 'modern' && mySeasons.indexOf(season) < 0) season = 'all';
    const tab = currentTab(p);
    const q = R.query(model, { team, season, league: lg });
    const r = wdl(team, season, lg);
    const crumbLg = lg !== 'all' ? lg : tl[0].league;
    const lgNow = lg !== 'all' ? [tl.find(x => x.league === lg)] : tl;
    const lead = lgNow.map(x => esc(x.league) + ' ' + seasonRange(x.seasons)).join(' · ');
    const extra = { season: season === 'all' ? '' : String(season), league: lg === 'all' ? '' : lg };
    const chips = tl.length < 2 ? '' : '<div class="chips">' + [{ league: 'all', label: '전체 기록 (통합)' }].concat(tl.map(x => ({ league: x.league, label: x.league + ' 기록 · ' + seasonRange(x.seasons) })))
      .map(x => '<a class="chip" style="--c:' + (LEAGUE_COLOR[x.league] || 'var(--chalk)') + '"' + (x.league === lg ? ' aria-current="true"' : '') +
        ' href="' + href('/team/' + encodeURIComponent(team), { league: x.league === 'all' ? '' : x.league, tab }) + '"><i></i>' + esc(x.label) + '</a>').join('') + '</div>';
    return '<a class="crumb" href="' + href('/teams', { league: crumbLg }) + '">← ' + esc(crumbLg || '구단') + ' 구단 목록</a><h1>' + esc(team) + '</h1>' +
      historyLine(team) + '<p class="lead">' + lead + ' · ' + r.n + '경기 ' + r.w + '승 ' + r.d + '무 ' + r.l + '패 · 득점 ' + r.gf + ' 실점 ' + r.ga + '</p>' + chips +
      coverage(team, season, lg) + teamSummary(q) + (lg === 'all' && tl.length > 1 ? leagueRecords(team, tl, season) : '') + managersSection(team, season, lg) + seasonSelect(season, mySeasons) + tabs('/team/' + encodeURIComponent(team), extra, tab) +
      foldBar() + q.lists.filter(l => l.group === tab).map(l => listHTML(l, true)).join('');
  }

  // ---------- 역대 통산 (1983~, 시즌 합계 층) ----------
  // 2012년까지는 포털의 시즌·대회별 합계(경기별 기록 없음), 2013년부터는 경기 단위 데이터로 계산한 값을 이어 붙인다.
  // 리그컵·슈퍼컵은 통산에 합치지 않고 따로 보여 준다. 골키퍼는 출장·실점·클린시트로 따로 본다.
  let career = null, careerLoading = false, teamHist = {};
  const CAREER_COMPS = [['league', 'K리그 통산'], ['K리그1', 'K리그1'], ['K리그2', 'K리그2'], ['플레이오프', '플레이오프'], ['리그컵', '리그컵'], ['슈퍼컵', '슈퍼컵']];
  const CAREER_MET = [['goals', '득점'], ['assists', '도움'], ['apps', '출장'], ['gk', '골키퍼']];
  async function loadCareer() {
    if (careerLoading) return; careerLoading = true;
    try {
      const [pl, se] = await Promise.all([fetchCSV('data/pre2013_players.csv'), fetchCSV('data/pre2013_seasons.csv')]);
      const tname = new Map(teamList.map(t => [t.team_code, t.name])), kname = new Map();
      model.players.forEach(pp => { if (pp.kleague_id) kname.set(pp.kleague_id, pp.name); });
      const P = new Map(); pl.forEach(r => P.set(r.portal_id, { id: r.portal_id, name: kname.get(r.portal_id) || r.name, birth: r.birth_date, pos: r.position, c: {}, last: 0, team: '', gk: {} }));
      const add = (o, k, a, g, s) => { const x = o[k] || (o[k] = [0, 0, 0]); x[0] += a; x[1] += g; x[2] += s; };
      se.forEach(r => {
        const p = P.get(r.portal_id); if (!p) return;
        const n = v => (v === '' ? 0 : +v), yr = +r.season;
        if (yr >= p.last) { p.last = yr; p.team = tname.get(r.team_code) || r.portal_team; }
        if (p.pos === 'GK') add(p.gk, r.competition, n(r.apps), n(r.conceded), n(r.clean_sheets));
        else if (yr <= 2012) add(p.c, r.competition, n(r.apps), n(r.goals), n(r.assists));
      });
      // 2013년 이후 (필드 선수): 경기 단위 데이터. 같은 사람은 kleague_id(=포털 번호)로 묶는다
      ['플레이오프', 'K리그2', 'K리그1'].forEach(lg => {      // 마지막에 K리그1 소속이 남도록
        R.query(model, { league: lg, season: 'modern' }).table.forEach(t => {
          const pp = model.players.get(t.pid); if (!pp || !pp.kleague_id) return;
          let p = P.get(pp.kleague_id);
          if (!p) { p = { id: pp.kleague_id, name: pp.name, birth: pp.birth_date, pos: pp.position, c: {}, last: 0, team: '', gk: {} }; P.set(p.id, p); }
          if (p.pos === 'GK') return;
          add(p.c, lg, t.apps, t.goals, t.assists);
          if (t.team) { p.team = t.team; p.last = 2013; }
        });
      });
      career = P;
    } catch (e) { career = new Map(); }
    careerLoading = false;
    if (parseHash().path === '/career') route();
  }
  function careerRows(comp, met) {
    const parts = comp === 'league' ? ['K리그1', 'K리그2'] : [comp];
    const items = [];
    career.forEach(p => {
      if (met === 'gk') {
        if (p.pos !== 'GK') return;
        let a = 0, c = 0, cs = 0; parts.forEach(k => { const x = p.gk[k]; if (x) { a += x[0]; c += x[1]; cs += x[2]; } });
        if (a > 0) items.push({ p, v: cs, a, c });
      } else {
        if (p.pos === 'GK') return;
        let a = 0, g = 0, s = 0; parts.forEach(k => { const x = p.c[k]; if (x) { a += x[0]; g += x[1]; s += x[2]; } });
        const v = met === 'apps' ? a : met === 'goals' ? g : s;
        if (v > 0) items.push({ p, v, a, g, s });
      }
    });
    items.sort((x, y) => y.v - x.v || y.a - x.a || x.p.name.localeCompare(y.p.name, 'ko'));
    let rk = 0, prev = null;
    return items.slice(0, 120).map((it, i) => { if (it.v !== prev) { rk = i + 1; prev = it.v; } return Object.assign(it, { rank: rk }); });
  }
  function viewCareer(p) {
    if (!career) { loadCareer(); return '<a class="crumb" href="#/records">← 기록</a><h1>역대 통산</h1><p class="chnote">1983년부터의 시즌 기록을 불러오고 있어요…</p>'; }
    const comp = CAREER_COMPS.some(c => c[0] === p.get('comp')) ? p.get('comp') : 'league';
    const met = CAREER_MET.some(c => c[0] === p.get('met')) ? p.get('met') : 'goals';
    const seg = (items, key, cur) => '<nav class="seg cmp">' + items.map(c => '<a href="' + href('/career', Object.assign({ comp, met }, { [key]: c[0] })) + '"' + (c[0] === cur ? ' aria-current="true"' : '') + '>' + c[1] + '</a>').join('') + '</nav>';
    const rows = careerRows(comp, met).map(it => ({
      rank: it.rank, name: it.p.name, team: it.p.team, pid: it.p.id,
      value: it.v + (met === 'goals' ? '골' : met === 'assists' ? '개' : met === 'apps' ? '경기' : '경기 무실점'),
      sub: met === 'gk' ? it.a + '경기 출장 · ' + it.c + '실점' : it.a + '경기 출장' + (met === 'goals' ? ' · 도움 ' + it.s : met === 'assists' ? ' · 득점 ' + it.g : ' · 득점 ' + it.g + ' · 도움 ' + it.s),
    }));
    const title = (comp === 'league' ? 'K리그' : comp) + ' 통산 ' + (CAREER_MET.find(c => c[0] === met) || [])[1];
    const cup = comp === '리그컵' || comp === '슈퍼컵';
    return '<a class="crumb" href="#/records">← 기록</a><h1>역대 통산</h1>' +
      '<p class="lead">1983년부터 · 2012년까지는 시즌 합계, 2013년부터는 경기 기록 기준</p>' +
      seg(CAREER_COMPS, 'comp', comp) + seg(CAREER_MET, 'met', met) +
      listHTML({ id: 'career', title, rows, empty: '이 조건의 기록이 없어요' }) +
      '<p class="note">2012년까지는 한국프로축구연맹 데이터포털의 시즌별 합계를 옮긴 값이라 경기별 기록(득점 시각·나이 기록 등)은 없어요. ' +
      (cup ? '리그컵·슈퍼컵은 K리그 통산에 합치지 않고 따로 보여 줘요. ' : '') +
      (met === 'gk' ? '골키퍼는 포털 표가 출장·실점·무실점이라 따로 보여 주고, 전 시즌 포털 값을 그대로 써요. ' : '골키퍼는 \'골키퍼\' 탭에서 따로 봐요. ') +
      '옛 구단은 같은 구단으로 이어진 경우(예: 일화→성남, 유공→제주)만 현재 구단과 연결했어요.</p>';
  }
  function viewData() {
    const c = model.counts, m = model.missing;
    const order = { error: 0, warn: 1, info: 2 };
    const issues = model.issues.slice().sort((a, b) => order[a.level] - order[b.level]);
    const label = { error: '오류', warn: '확인', info: '참고' };
    let h = '<h1>데이터 현황</h1><p class="lead">' + (mode === 'sample'
      ? '지금은 data/ 폴더가 비어 있어서 샘플 데이터를 보여주고 있어요.'
      : '이 사이트는 data/ 폴더의 CSV 3개만으로 모든 기록을 계산해요.') + '</p>';
    h += '<table class="table"><tbody>' +
      [['경기', c.matches], ['선수', c.players], ['이벤트(득점·출장·카드)', c.events],
        ['출처가 비어 있는 행', m.matches + m.roster + m.events]]
        .map(x => '<tr><td>' + x[0] + '</td><td>' + x[1].toLocaleString('ko-KR') + '</td></tr>').join('') + '</tbody></table>';
    h += '<div class="h2">점검 결과</div>';
    h += issues.length
      ? issues.map(i => '<div class="issue"><span class="tag ' + i.level + '">' + label[i.level] + '</span><span>' + esc(i.message) + '</span></div>').join('')
      : '<p class="empty">문제가 발견되지 않았어요</p>';
    h += '<div class="h2">데이터 넣는 방법</div><ul class="guide">' +
      '<li><code>matches.csv</code> 경기 하나당 한 줄. 날짜는 <code>YYYY-MM-DD</code>.</li>' +
      '<li><code>roster.csv</code> 선수 한 명당 한 줄. 생년월일을 모르면 비워두세요. 추정해서 넣지 않아요.</li>' +
      '<li><code>events.csv</code> 선발(START)·교체(SUB_IN/SUB_OUT)·득점(GOAL)·자책(OWN_GOAL)·경고(YELLOW)·퇴장(RED). 도움은 GOAL 행의 <code>related_player_id</code>에 넣어요.</li>' +
      '<li>모든 행의 <code>source</code>에 공식 출처(주소)를 적어요. 비어 있으면 위 점검 결과에 표시돼요.</li>' +
      '<li>추가시간: 90+5분 골은 <code>minute</code>=90, <code>extra_minute</code>=5. 실제 추가시간은 <code>matches.csv</code>의 <code>first_half_extra</code>·<code>second_half_extra</code>에 적으면 출전 시간이 정확해져요. 비워 두면 이벤트에 적힌 값으로 계산해요.</li></ul>' +
      '<div class="dl"><a href="data/matches.csv" download>matches.csv 빈 양식</a><a href="data/roster.csv" download>roster.csv 빈 양식</a><a href="data/events.csv" download>events.csv 빈 양식</a></div>';
    return h;
  }

  init();
})();
