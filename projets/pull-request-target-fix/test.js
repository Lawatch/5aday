// node --test projets/pull-request-target-fix/test.js
const { test } = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const { spawnSync } = require('node:child_process');
const { diagnose } = require('./fix.js');

const wf = (steps, { on = 'on: pull_request_target', perms = '' } = {}) =>
  `name: x\n${on}\n${perms}jobs:\n  a:\n    runs-on: ubuntu-latest\n    steps:\n${steps}\n`;
const verdict = (...a) => diagnose(wf(...a), { name: 'a.yml' }).verdict;
const WRITE = 'permissions:\n  pull-requests: write\n';
const READ = 'permissions:\n  contents: read\n';
const HEAD = '      - uses: actions/checkout@v7\n        with:\n          ref: ${{ github.event.pull_request.head.sha }}\n      - run: npm test';

test('three forms of on', () => {
  for (const on of ['on: pull_request_target', "'on': [push, pull_request_target]",
    'on:\n  push:\n    branches: [main]\n  pull_request_target:\n    types: [opened]', 'on:\n- push\n- pull_request_target']) {
    assert.notEqual(verdict('      - run: echo 1', { on, perms: READ }), 'ok', on);
  }
  assert.equal(verdict('      - run: echo 1', { on: 'on: push # not pull_request_target' }), 'ok');
  assert.equal(verdict('      - run: echo pull_request_target', { on: 'on:\n  push:' }), 'ok');
});

test('pull request code next to a token is never re-allowed', () => {
  for (const steps of [HEAD, '      - run: gh pr checkout 1', '      - run: |\n          git fetch origin pull/1/head\n          make']) {
    const r = diagnose(wf(steps, { perms: WRITE }));
    assert.equal(r.verdict, 'split', steps);
    assert.equal(r.command, '');
  }
  assert.equal(verdict(HEAD + '\n        env:\n          K: ${{ secrets.KEY }}'), 'split');
  assert.equal(verdict(HEAD, { perms: 'permissions: { contents: write }\n' }), 'split');
});

test('a read-only build moves to pull_request', () => {
  const r = diagnose(wf(HEAD, { perms: READ }));
  assert.equal(r.verdict, 'switch');
  assert.match(r.files[0].text, /^on: pull_request$/m);
  assert.equal(diagnose(wf(HEAD, { on: 'on: [pull_request, pull_request_target]', perms: READ })).files.length, 0);
});

test('script injection blocks the command, env does not', () => {
  const bad = diagnose(wf('      - run: gh pr comment 1 -b "${{ github.event.pull_request.title }}"', { perms: WRITE }));
  assert.equal(bad.verdict, 'fix');
  assert.equal(bad.command, '');
  assert.equal(verdict('      - env:\n          T: ${{ github.event.pull_request.title }}\n        run: gh pr comment 1 -b "$T"', { perms: WRITE }), 'allow');
});

test('a called workflow is not judged', () => {
  const r = diagnose('on: pull_request_target\njobs:\n  a:\n    uses: ./.github/workflows/b.yml\n    secrets: inherit\n');
  assert.equal(r.verdict, 'look');
  assert.equal(r.command, '');
});

test('the policy is limited to the file and keeps its other events', () => {
  const r = diagnose(wf('      - uses: some/cla@v2', { on: 'on:\n  issue_comment:\n  pull_request_target:\n', perms: WRITE }),
    { name: '.github/workflows/cla.yml', repo: 'me/app' });
  assert.equal(r.verdict, 'allow');
  const body = JSON.parse(r.command.split("<<'JSON'\n")[1].replace(/\nJSON$/, ''));
  assert.deepEqual(body.conditions.workflow_path.include, ['.github/workflows/cla.yml']);
  assert.deepEqual(body.rules[0].parameters.allowed_events, ['issue_comment', 'pull_request_target']);
  assert.match(r.command, /repos\/me\/app\//);
});

test('the labeler keeps its options', () => {
  const r = diagnose(wf('      - name: Label\n        uses: actions/labeler@v6\n        with:\n          sync-labels: true\n          configuration-path: .github/l.yml', { perms: WRITE }), { name: 'labeler.yml' });
  assert.equal(r.verdict, 'labeler');
  const text = r.files[1].text;
  assert.match(text, /uses: actions\/labeler@v6\n        with:\n          sync-labels: true\n          configuration-path: \.github\/l\.yml\n          pr-number: /);
  assert.doesNotMatch(text, /pull_request_target|checkout/);
  assert.match(text, /find-prs@[0-9a-f]{40}/);
  if (process.env.OUT) for (const f of r.files) fs.writeFileSync(path.join(process.env.OUT, f.name), f.text);
});

// find.sh with a fake gh that applies the real jq filter to a fixture.
function find(env, pulls) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'prs-'));
  fs.writeFileSync(dir + '/pulls.json', JSON.stringify(pulls));
  fs.writeFileSync(dir + '/gh', `#!/bin/bash\necho "$*" > "${dir}/args"\nwhile [[ $1 != --jq ]]; do shift; done\njq -r "$2" "${dir}/pulls.json"\n`, { mode: 0o755 });
  const r = spawnSync('bash', [__dirname + '/find-prs/find.sh'], { encoding: 'utf8', env: {
    PATH: dir + ':' + process.env.PATH, GITHUB_REPOSITORY: 'me/app', GITHUB_OUTPUT: dir + '/out', HEAD_OWNER: 'ann', HEAD_BRANCH: 'fix', HEAD_SHA: 'aaa', ...env } });
  return { status: r.status, out: fs.existsSync(dir + '/out') && fs.readFileSync(dir + '/out', 'utf8'), args: fs.existsSync(dir + '/args') && fs.readFileSync(dir + '/args', 'utf8') };
}
const pr = (number, sha) => ({ number, head: { sha } });

test('find.sh returns every pull request of the commit, and only those', () => {
  const r = find({}, [pr(9, 'aaa'), pr(7, 'aaa'), pr(5, 'old')]);
  assert.equal(r.out, 'numbers<<END_OF_NUMBERS\n9\n7\nEND_OF_NUMBERS\n');
  assert.match(r.args, /repos\/me\/app\/pulls .*head=ann:fix/);
  assert.equal(find({}, [pr(5, 'old')]).out, 'numbers<<END_OF_NUMBERS\nEND_OF_NUMBERS\n');
});

test('find.sh does not call the API when the fork is gone', () => {
  const r = find({ HEAD_OWNER: '' }, [pr(5, 'aaa')]);
  assert.equal(r.status, 0);
  assert.equal(r.args, false);
});
