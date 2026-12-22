// Search logic, shared by the page and by test_search.js.
const NAMES = {GB: 'United Kingdom', NL: 'Netherlands', IE: 'Ireland'};
const LEGAL = new Set(['ltd', 'limited', 'plc', 'llp', 'bv', 'nv', 'dac', 'uc', 'clg', 'the']);

const words = text => (text.normalize('NFKD').toLowerCase().replace(/\p{M}|['’.]/gu, '').replace(/&/g, ' and ')
  .match(/[\p{L}\p{N}]+/gu) || []);
const core = list => { const kept = list.filter(w => !LEGAL.has(w)); return kept.length ? kept : list; };

function prepare(country, data) {
  return data.rows.map(row => ({country, row, key: ' ' + core(words(row[0])).join(' ') + ' '}));
}

// Every typed word must start a word of the name. Exact names come first, then names starting with the query.
function find(entries, query, country, city) {
  const digits = query.replace(/\s/g, '');
  const kvk = /^\d{7,8}$/.test(digits) && digits.padStart(8, '0');
  const wanted = core(words(query)), phrase = ' ' + wanted.join(' ');
  city = city.trim().toLowerCase();
  if (!wanted.length && !city) return [];
  const groups = [[], [], [], []];
  for (const entry of entries) {
    if (country && entry.country !== country) continue;
    if (city && (entry.country !== 'GB' || !entry.row[1].toLowerCase().includes(city))) continue;
    if (kvk && entry.country === 'NL' && entry.row[1].padStart(8, '0') === kvk) { groups[0].push(entry); continue; }
    if (!wanted.every(w => entry.key.includes(' ' + w))) continue;
    groups[entry.key === phrase + ' ' ? 0 : entry.key.startsWith(phrase + ' ') ? 1 : entry.key.startsWith(phrase) ? 2 : 3].push(entry);
  }
  return groups.flat();
}

// Check of a whole list: the best entry per country whose name is, or starts with, the given name.
function indexByFirstWord(entries) {
  const index = new Map();
  for (const entry of entries) {
    const first = entry.key.slice(1, entry.key.indexOf(' ', 1));
    if (!index.has(first)) index.set(first, []);
    index.get(first).push(entry);
  }
  return index;
}

function checkList(lines, index, entries) {
  return lines.map(line => {
    const phrase = ' ' + core(words(line)).join(' ') + ' ', result = {line, GB: null, NL: null, IE: null};
    if (/^\d{7,8}$/.test(line.replace(/\s/g, ''))) result.NL = find(entries, line, 'NL', '')[0] ?? null;
    else for (const entry of index.get(phrase.split(' ')[1]) ?? []) {
      if (!entry.key.startsWith(phrase)) continue;
      const best = result[entry.country];
      if (!best || entry.key.length < best.key.length) result[entry.country] = entry;
    }
    return result;
  });
}

// Quotes protect commas; the leading apostrophe stops a spreadsheet from running a name as a formula.
const csvCell = value => '"' + String(value).replace(/^[=+\-@]/, "'$&").replace(/"/g, '""') + '"';

function describe({country, row}, data) {
  if (country === 'GB') return [
    [NAMES.GB, row[1]].filter(Boolean).join(', '),
    row[2].map(i => data.labels[i]).join(', '),
    row[3].map(i => data.labels[i]).join(', ')];
  if (country === 'NL') return [NAMES.NL, 'Recognised sponsor for work' + (row[1] ? ', KvK ' + row[1] : '')];
  return [NAMES.IE, 'Permits issued: ' + data.years.map((y, i) => `${row[1][i]} in ${y}`).join(', ')];
}

if (typeof document !== 'undefined') {
  const $ = id => document.getElementById(id), registers = {}, failed = [], PAGE = 30;
  let entries = [], hits = [], shown = 0, pending = 3, timer;

  const more = () => {
    for (const hit of hits.slice(shown, shown + PAGE)) {
      const li = document.createElement('li'), name = document.createElement('strong');
      name.textContent = hit.row[0];
      li.append(name, ...describe(hit, registers[hit.country]).map(line =>
        Object.assign(document.createElement('span'), {textContent: line})));
      $('results').append(li);
    }
    shown = Math.min(shown + PAGE, hits.length);
    $('more').hidden = shown >= hits.length;
  };

  const run = () => {
    const q = $('q').value.trim(), city = $('city').value.trim(), country = $('country').value;
    hits = find(entries, q, country, city);
    shown = 0;
    $('results').replaceChildren();
    more();
    const state = [];
    if (q || city) state.push(hits.length ? `${hits.length.toLocaleString('en')} result${hits.length > 1 ? 's' : ''}.`
      : pending ? '' : 'No match. Try the legal name, or fewer words.');
    else if (!pending) state.push(`${entries.length.toLocaleString('en')} employers ready to search.`);
    if (pending) state.push('Loading the registers…');
    if (failed.length) state.push(`Could not load: ${failed.map(c => NAMES[c]).join(', ')}. Reload the page to try again.`);
    $('status').textContent = state.filter(Boolean).join(' ');
  };

  // The search stays after the # sign, so it is never sent to a server.
  const save = () => {
    const now = Object.fromEntries(['q', 'country', 'city'].map(id => [id, $(id).value.trim()]).filter(x => x[1]));
    history.replaceState(null, '', Object.keys(now).length ? '#' + new URLSearchParams(now) : location.pathname);
  };
  for (const [id, value] of new URLSearchParams(location.hash.slice(1)))
    if (['q', 'country', 'city'].includes(id)) $(id).value = value;

  $('form').addEventListener('submit', event => event.preventDefault());
  $('form').addEventListener('input', () => { clearTimeout(timer); timer = setTimeout(() => { save(); run(); }, 200); });
  $('more').addEventListener('click', more);
  $('want').addEventListener('click', async () => {
    $('want').disabled = true;
    const sent = await window.mesurer?.('interet');
    $('want').textContent = sent ? 'Thank you, noted' : 'Not recorded, sorry';
  });

  const MAX = 1000;
  let index, csv = '';
  $('check').addEventListener('click', () => {
    const lines = [...new Set($('list').value.split('\n').map(l => l.trim()).filter(Boolean))];
    if (pending || !lines.length) {
      $('list-status').textContent = pending ? 'The registers are still loading. Try again in a moment.' : 'Paste at least one name.';
      return;
    }
    index ??= indexByFirstWord(entries);
    const checked = checkList(lines.slice(0, MAX), index, entries), codes = Object.keys(NAMES);
    const text = (entry, code) => entry ? entry.row[0] : failed.includes(code) ? 'Not checked' : 'No match';
    const rows = checked.map(r => [r.line, ...codes.map(c => text(r[c], c))]);
    const table = $('list-table');
    table.replaceChildren();
    for (const [i, row] of [['Your list', ...codes.map(c => NAMES[c])], ...rows].entries()) {
      const tr = table.insertRow();
      for (const value of row) tr.append(Object.assign(document.createElement(i ? 'td' : 'th'), {textContent: value}));
    }
    csv = '\ufeff' + [['employer', ...codes.map(c => NAMES[c])], ...rows].map(r => r.map(csvCell).join(',')).join('\r\n');
    const matched = checked.filter(r => codes.some(c => r[c])).length;
    $('list-status').textContent = `${matched} of ${checked.length} found in at least one country.`
      + (lines.length > MAX ? ` Only the first ${MAX} names were checked.` : '');
    $('download').hidden = false;
    window.mesurer?.('liste');
  });
  $('download').addEventListener('click', () => {
    const url = URL.createObjectURL(new Blob([csv], {type: 'text/csv'}));
    Object.assign(document.createElement('a'), {href: url, download: 'visa-sponsor-check.csv'}).click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  });

  for (const country of Object.keys(NAMES)) fetch(`data/${country.toLowerCase()}.json`)
    .then(response => { if (!response.ok) throw new Error(response.status); return response.json(); })
    .then(data => { registers[country] = data; entries = entries.concat(prepare(country, data)); })
    .catch(() => failed.push(country))
    .finally(() => { pending--; run(); });
} else module.exports = {prepare, find, describe, indexByFirstWord, checkList, csvCell};
