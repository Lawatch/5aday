// Diagnoses a GitHub Actions workflow blocked by the pull_request_target default policy (December 2, 2026).
// Works on text, never on a full YAML model: when something is unclear, it says so instead of guessing.
(root => {
  const FIND_PRS = 'lawatch/5aday/projets/pull-request-target-fix/find-prs@89c66860ed33b24dbe589983bc7f65dca65083f6';
  const indent = l => l.match(/^ */)[0].length;
  const clean = l => l.replace(/(^|\s)#.*$/, '$1').trimEnd();
  const unquote = s => s.trim().replace(/^(['"])(.*)\1$/, '$2');

  // Events of the top-level `on:` key, in its three YAML forms.
  function events(lines) {
    const at = lines.findIndex(l => /^(on|'on'|"on")\s*:/.test(l));
    if (at < 0) return [];
    const inline = lines[at].replace(/^[^:]*:/, '').trim();
    if (inline) return inline.replace(/^\[|\]$/g, '').split(',').map(unquote).filter(Boolean);
    const found = [];
    let level = null;
    for (const l of lines.slice(at + 1)) {
      if (!l.trim()) continue;
      const dash = /^\s*- /.test(l);
      if (indent(l) === 0 && !dash) break;
      level ??= indent(l);
      if (indent(l) === level) found.push(unquote(l.trim().replace(/^- /, '').replace(/:.*$/, '')));
    }
    return found;
  }

  // Text executed as code: `run:` and github-script `script:` values.
  function scripts(lines) {
    const out = [];
    for (let i = 0; i < lines.length; i++) {
      const m = lines[i].match(/^(\s*(?:- )?)(run|script):\s*(.*)$/);
      if (!m) continue;
      if (!/^[|>]/.test(m[3])) { out.push(m[3]); continue; }
      while (i + 1 < lines.length && (!lines[i + 1].trim() || indent(lines[i + 1]) > m[1].length)) out.push(lines[++i]);
    }
    return out.join('\n');
  }

  function facts(text) {
    const lines = text.replace(/\r/g, '').replace(/\t/g, '  ').split('\n').map(clean);
    const body = lines.join('\n');
    const code = scripts(lines);
    const uses = [...body.matchAll(/^\s*(?:- )?uses:\s*(\S+)/gm)].map(m => unquote(m[1]));
    return {
      lines, uses,
      events: events(lines),
      headCode: /^\s*ref:.*(pull_request\.(head|merge_commit_sha)|head_ref|refs\/pull|event\.number)/m.test(body)
        || /^\s*repository:.*pull_request\.head/m.test(body)
        || /allow-unsafe-pr-checkout:\s*['"]?true/.test(body)
        || /gh pr checkout|git (fetch|pull|clone)[^\n]*(pull\/|head)/i.test(code),
      secrets: /secrets:\s*inherit/.test(body) || [...body.matchAll(/secrets(?:\.|\[['"])(\w+)/g)].some(m => m[1] !== 'GITHUB_TOKEN'),
      write: /:\s*['"]?write(-all)?['"]?\s*[,}]?\s*$/m.test(body) || /:\s*write\s*[,}]/.test(body),
      // Without a permissions key, the token can be read-only or read-write: it depends on the repository settings.
      declared: /^\s*permissions:/m.test(body),
      injection: /\$\{\{[^}]*(github\.head_ref|github\.event\.pull_request\.(title|body|head\.(ref|label|repo\.\w+)))/.test(code),
      called: uses.filter(u => /\.github\/workflows\//.test(u)),
      labeler: uses.find(u => /^actions\/labeler@/.test(u))
    };
  }

  // Keeps the options the workflow gives to actions/labeler.
  function labelerOptions(lines) {
    let i = lines.findIndex(l => /uses:\s*['"]?actions\/labeler@/.test(l));
    const dash = /^\s*- /.test(lines[i]);
    const level = indent(lines[i]) + (dash ? 2 : 0);
    const out = [];
    let inWith = false;
    while (++i < lines.length) {
      const l = lines[i];
      if (!l.trim()) continue;
      if (indent(l) < level) break;
      if (indent(l) === level) { inWith = /^\s*with:\s*$/.test(l); continue; }
      if (inWith && !/^\s*pr-number:/.test(l)) out.push(l.slice(level));
    }
    const base = out.length ? indent(out[0]) : 0;
    return out.map(l => '          ' + l.slice(base));
  }

  function labelerPair(f, name) {
    return [
      { name: 'pr-signal.yml', text: `name: PR signal
on:
  pull_request:
    types: [opened, synchronize, reopened]
permissions: {}
jobs:
  signal:
    runs-on: ubuntu-latest
    steps:
      - run: echo "The labeler starts when this run ends."
` },
      { name, text: `name: Label pull requests
on:
  workflow_run:
    workflows: [PR signal]
    types: [completed]
permissions:
  contents: read
  pull-requests: write
jobs:
  label:
    if: github.event.workflow_run.event == 'pull_request'
    runs-on: ubuntu-latest
    steps:
      - id: prs
        # Looks up the pull request, forks included. Pinned to a full commit SHA.
        uses: ${FIND_PRS}
      - if: steps.prs.outputs.numbers != ''
        uses: ${f.labeler}
        with:
${[...labelerOptions(f.lines), '          pr-number: ${{ steps.prs.outputs.numbers }}'].join('\n')}
` }
    ];
  }

  function policy(f, path, repo) {
    const body = {
      name: `Allow pull_request_target in ${path.split('/').pop()}`, enforcement: 'active',
      conditions: { workflow_path: { include: [path], exclude: [] } },
      rules: [{ type: 'restrict_action_events', parameters: { allowed_events: f.events.filter(e => e !== 'workflow_call') } }]
    };
    return `gh api -X POST repos/${repo || 'OWNER/REPO'}/actions/policies --input - <<'JSON'\n${JSON.stringify(body, null, 2)}\nJSON`;
  }

  function diagnose(text, { name = 'workflow.yml', repo = '' } = {}) {
    const f = facts(text);
    const file = name.split('/').pop();
    const path = '.github/workflows/' + file;
    const result = (verdict, title, why, more = {}) => ({ verdict, title, why, files: [], command: '', name: file, ...more });

    if (!f.events.includes('pull_request_target')) {
      return result('ok', 'Not affected', ['This file does not start on pull_request_target.']);
    }
    if (f.headCode && (f.secrets || f.write)) {
      return result('split', 'Split it: do not re-allow it as it is', [
        'It fetches code from the pull request and also has secrets or a write token. A stranger could take them over.',
        'Move the steps that build or test to a pull_request workflow with read-only permissions.',
        'Move the steps that comment, label or deploy to a workflow_run workflow that never checks out the pull request.',
        'In that second workflow, treat every artifact from the first one as untrusted.'
      ]);
    }
    if (f.called.length) {
      return result('look', 'Check the workflow it calls first', [
        `The real work is in ${f.called.join(', ')}, which this check cannot see.`,
        'Check that file. The trigger to change stays in this one.'
      ]);
    }
    const readOnly = !f.secrets && !f.write;
    if (readOnly && (f.headCode || f.declared)) {
      const why = ['It uses no secret and asks for no write permission, so pull_request is enough.',
        'With pull_request, runs from first-time contributors can wait for your approval, and a pull request with a merge conflict does not run.'];
      if (!f.declared) why.push('It has no permissions key. If a step comments or labels, it will fail on pull requests from forks.');
      if (f.events.includes('pull_request')) {
        return result('switch', 'Remove the pull_request_target trigger', [...why, 'The file already starts on pull_request. Delete the pull_request_target part.']);
      }
      return result('switch', 'Use pull_request instead', why, {
        files: [{ name: file, text: text.replace(/\bpull_request_target\b/g, 'pull_request') }]
      });
    }
    if (f.injection) {
      return result('fix', 'Fix a script injection before you re-allow it', [
        'A script contains text the pull request author controls, such as the title or branch name. It can run commands with your token.',
        'Pass that text through env and read it as a quoted shell variable. Then check the file again.'
      ]);
    }
    const command = policy(f, path, repo);
    const allow = [
      'The command needs admin rights on the repository. You can do the same in Settings, Actions, Policies.',
      'The policy covers this file only. Look at Policy insights afterwards, because an organization policy can also apply.'
    ];
    const others = f.uses.filter(u => !/^actions\/(checkout|labeler)@/.test(u));
    if (f.labeler && !others.length && !f.secrets && !scripts(f.lines).trim() && f.events.length === 1) {
      const why = ['It only runs actions/labeler and never fetches pull request code.',
        'Option 1: these two files label pull requests from forks without pull_request_target. Labels start working once both are on the default branch.',
        'Option 2: keep your file and re-allow it with the command.', ...allow];
      if (/@v[1-4](\.|$)/.test(f.labeler)) why.push('Your actions/labeler version is old. Several pull requests at once need a recent version.');
      return result('labeler', 'Two ways to bring the labeler back', why, { files: labelerPair(f, file), command });
    }
    const why = ['No step that fetches pull request code was found, and it needs a secret or a write token.', ...allow];
    if (others.length) why.push(`Check that these actions do not fetch pull request code themselves: ${[...new Set(others)].join(', ')}.`);
    if (!f.declared) why.push('Add a permissions key with only what the job needs.');
    return result('allow', 'Re-allow this one file', why, { command });
  }

  if (typeof module !== 'undefined') module.exports = { diagnose };
  else root.diagnose = diagnose;
})(globalThis);
