// node tests/test_search.js : checks the search on the published data.
const assert = require('node:assert'), fs = require('node:fs'), path = require('node:path');
const {prepare, find, describe, indexByFirstWord, checkList, csvCell} = require('../search.js');
const data = {}, entries = [];
for (const c of ['GB', 'NL', 'IE']) {
  data[c] = JSON.parse(fs.readFileSync(path.join(__dirname, '../data', c.toLowerCase() + '.json')));
  for (const e of prepare(c, data[c])) entries.push(e);
}
const names = (...a) => find(entries, ...a).map(e => e.row[0]);
assert(names('booking.com', 'NL', '')[0].startsWith('Booking.com'));
assert.equal(names('16051874', '', '').length, 1);
assert(names('zurich insurance', 'IE', '').includes('Zurich Insurance Europe AG'));
assert.equal(names('totally unknown firm xyz', '', '').length, 0);
assert.equal(names('', '', '').length, 0);
assert(find(entries, '', '', 'leeds').every(e => e.country === 'GB' && /leeds/i.test(e.row[1])));
const [google, kvk, none] = checkList(['Google', '16051874', 'Totally Unknown XYZ'], indexByFirstWord(entries), entries);
assert(google.GB && google.NL && google.IE);
assert(kvk.NL && !kvk.GB);
assert(!none.GB && !none.NL && !none.IE);
assert.equal(csvCell('=A"1'), '"\'=A""1"');
const start = performance.now();
find(entries, 'care', '', '');
const ms = performance.now() - start;
for (const c of ['GB', 'NL', 'IE']) console.log(describe(find(entries, 'google', c, '')[0] ?? find(entries, 'a', c, '')[0], data[c]));
console.log('OK', entries.length, 'employers,', ms.toFixed(0), 'ms per search');
