'use strict';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls;
                                 if (text != null) e.textContent = text; return e; };
// Only plain web addresses become links; anything else in the data is shown as text.
const safeUrl = u => { try { const x = new URL(u); return x.protocol === 'https:' || x.protocol === 'http:' ? x.href : null; } catch { return null; } };
const link = (href, text, cls) => {
  const url = safeUrl(href);
  if (!url) return el('span', cls, text);
  const a = el('a', cls, text); a.href = url; a.rel = 'noopener noreferrer'; a.referrerPolicy = 'no-referrer'; return a;
};
const utc = iso => new Date(iso + 'T12:00:00Z');
const part = (iso, opt) => utc(iso).toLocaleDateString('en-GB', { ...opt, timeZone: 'UTC' });
const fmt = iso => part(iso, { year: 'numeric', month: 'short', day: 'numeric' });
const due = iso => new Date(iso + 'T23:59:59-12:00');   // end of day, Anywhere on Earth
const pad = n => String(n).padStart(2, '0');
const DAY = 864e5, RUNWAY_DAYS = 120, WINDOW_DAYS = 183;
// How each "not collected" reason from data/todos.json reads on a tentative row.
const WHY = {
  'robots': 'official site does not allow automated reading, check it directly',
  'not-published': 'this edition\'s site is not published yet',
  'edition': 'official site still shows the previous edition',
  'no-deadline': 'site is live, deadline not announced yet',
  'no-adapter': 'site is not read automatically yet',
  'layout-changed': 'site layout changed, being updated',
  'fetch': 'site temporarily unreachable',
};
let records = [], series = {}, todos = [], inventory = { sites: [], rollover_candidates: [] }, next = null, showAll = new URLSearchParams(location.search).has('all');

const roundsOf = r => r.rounds && r.rounds.length ? r.rounds
  : [{ track: '', abstract_deadline: r.abstract_deadline, deadline: r.deadline, deadline_label: r.deadline_label }];
const shift = (iso, years) => { const d = utc(iso); d.setUTCFullYear(d.getUTCFullYear() + years); return d.toISOString().slice(0, 10); };
const seriesName = s => (series[s] && series[s].name) || s.toUpperCase();

// One entry per submission round.  The date an entry counts down to is the abstract deadline
// while that is still open, and the full-paper deadline afterwards.
function confirmedEntries(now) {
  const out = [];
  for (const r of records) for (const rd of roundsOf(r)) {
    if (due(rd.deadline) < now) continue;
    const abstractOpen = rd.abstract_deadline && due(rd.abstract_deadline) >= now;
    const target = abstractOpen ? rd.abstract_deadline : rd.deadline;
    out.push({ kind: 'confirmed', r, rd, target, phase: abstractOpen || /abstract only/i.test(rd.track) ? 'abstract' : 'full paper', ms: due(target) - now,
               name: r.name, rating: r.rating, keywords: r.keywords || [], text: `${r.name} ${rd.track} ${r.location || ''} ${(r.keywords || []).join(' ')}` });
  }
  return out;
}

// Next editions whose own details are not available yet.  An edition is listed only when the
// previous edition has already taken place; its dates are the previous edition's, moved forward.
function tentativeEntries(now) {
  const have = new Set(records.map(r => r.id)), seen = new Set(), out = [], untracked = [];
  const add = (s, year, url, linked, why) => {
    const id = `${s}-${year}`;
    if (have.has(id) || seen.has(id)) return;
    seen.add(id);
    const name = `${seriesName(s)} ${year}`;
    const base = records.filter(r => r.series === s && r.year < year).sort((a, b) => b.year - a.year)[0];
    if (!base) { if (!untracked.some(x => x.series === s)) untracked.push({ series: s, name, url, why }); return; }
    if (records.some(r => r.series === s && r.year > year)) return;
    if (base.conference_end && due(base.conference_end) >= now) return;     // previous edition still to come
    for (const rd of roundsOf(base)) {
      const paper = shift(rd.deadline, year - base.year), abs = rd.abstract_deadline && shift(rd.abstract_deadline, year - base.year);
      if (due(paper) < now) continue;
      const target = abs && due(abs) >= now ? abs : paper;
      const meta = series[s] || {};
      out.push({ kind: 'tentative', name, url, linked, why, base, rd, target, ms: due(target) - now,
                 rating: meta.rating, keywords: meta.keywords || [], text: `${name} ${rd.track} ${(meta.keywords || []).join(' ')}` });
    }
  };
  for (const t of todos.filter(t => t.scope === 'conference' && WHY[t.kind])) {
    const m = t.id.match(/^(.*)-(\d{4})$/);
    if (m) add(m[1], +m[2], t.url, t.kind !== 'not-published', WHY[t.kind]);
  }
  for (const c of inventory.rollover_candidates)
    add(c.series, c.year, c.url, false, /not checked/.test(c.detail) ? WHY.robots : 'new site not published yet');
  return { out, untracked };
}

function dots(rating) {
  const box = el('span', 'dots');
  if (!rating) return box;
  box.title = `Standing ${rating} of 5 (editorial rating)`;
  box.setAttribute('role', 'img'); box.setAttribute('aria-label', box.title);
  for (let i = 1; i <= 5; i++) box.append(el('i', i <= rating ? 'on' : ''));
  return box;
}

function head(e, href) {
  const name = el('div', 'conf'); name.append(href ? link(href, e.name) : e.name);
  if (e.rd.track) name.append(el('span', 'tag', e.rd.track));
  const info = el('div', 'info'); info.append(dots(e.rating));
  for (const k of e.keywords) info.append(el('span', 'kw', k));
  return [name, info];
}

function dueLine(label, iso, state) {
  const s = el('span', 'due ' + state); s.append(el('em', null, label), ' ' + fmt(iso));
  if (state === 'gone') s.append(el('small', null, ' passed'));
  return s;
}

function row(e, now) {
  const { r, rd } = e, days = Math.floor(e.ms / DAY);
  const li = el('div', 'row ' + (days < 14 ? 'hot' : days < 45 ? 'warm' : 'calm'));
  const when = el('div', 'when');
  when.append(el('div', 'm', part(e.target, { month: 'short' })), el('div', 'd', part(e.target, { day: 'numeric' })),
              el('div', 'w', part(e.target, { weekday: 'short' })));

  const main = el('div');
  const [name, info] = head(e, r.website);
  if (r.stale) name.append(el('span', 'tag', 'not re-checked recently'));
  if (r.source === 'secondary') name.append(link(r.secondary.url, `unverified · via ${r.secondary.name}`, 'tag via'));
  const dues = el('div', 'dues');
  if (rd.abstract_deadline) dues.append(dueLine('Abstract', rd.abstract_deadline, e.phase === 'abstract' ? 'now' : 'gone'));
  const talkOnly = /abstract only/i.test(rd.track);
  dues.append(dueLine(talkOnly ? 'Abstract' : 'Full paper', rd.deadline, e.phase === 'abstract' && !talkOnly ? 'later' : 'now'));
  const meta = el('div', 'meta');
  meta.append(el('span', null, r.location || 'Location tentative'), el('span', null, r.conference_dates || 'Conference dates tentative'));
  main.append(name, info, dues, meta);

  const left = el('div', 'left');
  const n = el('div', 'n', days >= 1 ? String(days) : `${Math.floor(e.ms / 36e5)}h ${pad(Math.floor(e.ms % 36e5 / 6e4))}m`);
  n.append(el('small', null, days >= 1 ? (days === 1 ? 'day' : 'days') : ''));
  const bar = el('div', 'runway'); const fill = el('i');
  fill.style.width = Math.max(4, Math.round(100 * (1 - Math.min(days, RUNWAY_DAYS) / RUNWAY_DAYS))) + '%';
  bar.append(fill); left.append(n, el('div', 'to', 'to ' + e.phase), bar);
  li.append(when, main, left);
  return li;
}

function tentativeRow(e) {
  const li = el('div', 'row tentative');
  const when = el('div', 'when');
  when.append(el('div', 'm', 'around'), el('div', 'd', part(e.target, { month: 'short' })), el('div', 'w', e.target.slice(0, 4)));
  const main = el('div');
  const [name, info] = head(e, e.linked ? e.url : null);
  const dues = el('div', 'dues');
  const last = [];
  if (e.rd.abstract_deadline) last.push(`abstract ${fmt(e.rd.abstract_deadline)}`);
  last.push(`full paper ${fmt(e.rd.deadline)}`);
  dues.append(el('span', 'due later', `Not announced. Last edition: ${last.join(', ')}`));
  if (e.base.source === 'secondary') dues.append(link(e.base.secondary.url, `via ${e.base.secondary.name}`, 'src'));
  const meta = el('div', 'meta'); meta.append(el('span', null, e.why[0].toUpperCase() + e.why.slice(1)));
  main.append(name, info, dues, meta);
  const left = el('div', 'left'); left.append(el('span', 'chip', 'Tentative'));
  li.append(when, main, left);
  return li;
}

function monthHead(title) {
  const h = el('div', 'month'); h.append(el('h3', null, title)); return h;
}

function render() {
  const q = $('q').value.trim().toLowerCase(), now = Date.now();
  const inWindow = e => showAll || e.ms <= WINDOW_DAYS * DAY;
  const confirmed = confirmedEntries(now).filter(inWindow).sort((a, b) => a.ms - b.ms);
  const { out: tent, untracked } = tentativeEntries(now);
  const tentative = tent.filter(inWindow);
  const all = [...confirmed, ...tentative].sort((a, b) => a.target.localeCompare(b.target) || (a.kind > b.kind ? 1 : -1) || a.name.localeCompare(b.name));

  next = all.find(e => e.kind === 'confirmed') || null;
  $('board').hidden = !next;
  if (next) {
    const { r, rd } = next;
    $('b-eyebrow').textContent = next.phase === 'abstract' ? 'Next deadline · abstract' : 'Next deadline · full paper';
    $('b-name').textContent = r.name + (rd.track ? ` · ${rd.track}` : '');
    const long = iso => part(iso, { weekday: 'long', day: 'numeric', month: 'long', year: 'numeric' });
    $('b-what').textContent = next.phase === 'abstract'
      ? (rd.abstract_deadline && due(rd.abstract_deadline) >= now ? `Abstract due ${long(rd.abstract_deadline)} · full paper due ${fmt(rd.deadline)}` : `Abstract due ${long(rd.deadline)}`)
      : `Full paper due ${long(rd.deadline)}`;
    $('b-where').textContent = [r.location, r.conference_dates].filter(Boolean).join(' · ');
    $('b-links').replaceChildren(link(r.website, 'Official site', 'btn'), link(r.dates_url, 'Dates page', 'btn ghost'));
    tick();
  }

  const shown = all.filter(e => !q || e.text.toLowerCase().includes(q)), out = [];
  const label = iso => part(iso, { month: 'long', year: 'numeric' });
  let current = '';
  for (const e of shown) {
    const m = label(e.target);
    if (m !== current) { current = m; out.push(monthHead(m)); }
    out.push(e.kind === 'confirmed' ? row(e, now) : tentativeRow(e));
  }
  if (!shown.length) out.push(el('p', 'empty', q ? 'No conference matches your search.' : 'No deadlines are published for this period.'));
  $('timeline').replaceChildren(...out);

  const tally = $('tally'); tally.replaceChildren();
  [[confirmed.length, 'confirmed'], [tentative.length, 'tentative']].forEach(([n, t], i) => {
    if (i) tally.append(' · '); tally.append(el('b', null, n), ' ' + t); });
  tally.append(showAll ? ' · all dates' : ' · next 6 months');
  $('all').textContent = showAll ? 'Show next 6 months only' : 'Show later deadlines';

  const u = $('untracked'); u.replaceChildren(); u.hidden = !untracked.length;
  if (untracked.length) {
    u.append('Not listed because their dates could not be read: ');
    untracked.forEach((x, i) => { if (i) u.append(', '); u.append(link(x.url, x.name), ` (${x.why})`); });
    u.append('.');
  }
}

function tick() {
  if (!next) return;
  const ms = due(next.target) - Date.now();
  if (ms < 0) return render();
  $('c-d').textContent = Math.floor(ms / DAY);
  $('c-h').textContent = pad(Math.floor(ms % DAY / 36e5));
  $('c-m').textContent = pad(Math.floor(ms % 36e5 / 6e4));
  $('c-s').textContent = pad(Math.floor(ms % 6e4 / 1e3));
}

async function load() {
  const get = u => fetch(u, { cache: 'no-cache' }).then(r => { if (!r.ok) throw new Error(u + ': HTTP ' + r.status); return r.json(); });
  try {
    const [c, t] = await Promise.all([get('data/conferences.json'), get('data/todos.json')]);
    records = c.conferences; series = c.series || {}; todos = t.todos;
    $('stamp').textContent = 'Last checked on ' + new Date(c.generated_at)
      .toLocaleDateString('en-GB', { year: 'numeric', month: 'long', day: 'numeric', timeZone: 'UTC' });
    inventory = await get('data/official_sites.json').catch(() => inventory);
    render();
    setInterval(tick, 1000); setInterval(render, 60000);
  } catch (err) {
    $('timeline').replaceChildren(el('p', 'empty', 'The deadline data could not be loaded (' + err.message + '). Reload the page to try again.'));
  }
}
$('q').addEventListener('input', render);
$('all').addEventListener('click', () => { showAll = !showAll; render(); });
load();
