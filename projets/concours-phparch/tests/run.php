<?php
// php tests/run.php (after composer install in listings/)
declare(strict_types=1);
require __DIR__ . '/../listings/vendor/autoload.php';

$failed = 0;
$is = function (string $what, mixed $want, mixed $got) use (&$failed) {
    if ($want !== $got) {
        $failed++;
        echo "FAIL $what: ", var_export($got, true), "\n";
    }
};
$job = function (string $steps, string $perms = "permissions:\n  pull-requests: write\n", string $on = 'on: pull_request_target', string $extra = '') {
    $r = (new WorkflowAudit())->audit("$on\n$perms" . "jobs:\n  a:\n    runs-on: x\n$extra    steps:\n$steps\n");
    return $r['a'] ?? null;
};
$echo = '      - run: echo 1';
$read = "permissions:\n  contents: read\n";
$checkout = fn(string $ref) => "      - uses: actions/checkout@v6\n        with:\n          ref: $ref";

foreach (['on: pull_request_target', '"on": [push, pull_request_target]', "on:\n  push:\n  pull_request_target:", "on:\n- pull_request_target"] as $on) {
    $is($on, Verdict::Allow, $job($echo, on: $on));
}
$is('other event', null, $job($echo, on: 'on: push # pull_request_target'));

foreach (['${{ github.event.pull_request.head.sha }}', '${{ github.head_ref }}', 'refs/pull/${{ github.event.number }}/merge', '${{ steps.x.outputs.sha }}'] as $ref) {
    $is($ref, Verdict::Split, $job($checkout($ref)));
}
foreach (['${{ github.base_ref }}', '${{ github.event.pull_request.base.sha }}', 'main'] as $ref) {
    $is($ref, Verdict::Allow, $job($checkout($ref)));
}
foreach (['gh pr checkout 1', 'git fetch origin pull/1/head', 'git checkout "$HEAD_SHA"'] as $cmd) {
    $is($cmd, Verdict::Split, $job("      - run: |\n          $cmd"));
}
$is('git rev-parse HEAD', Verdict::Allow, $job('      - run: git rev-parse HEAD'));
$head = $checkout('${{ github.head_ref }}');
$is('no permissions key', Verdict::Split, $job($head, ''));
$is('empty permissions', Verdict::Switch, $job($head, "permissions: {}\n"));
$is('read-all', Verdict::Switch, $job($head, "permissions: read-all\n"));
$is('write-all', Verdict::Split, $job($head, "permissions: write-all\n"));
$is('job overrides workflow', Verdict::Switch, $job($head, extra: "    permissions:\n      contents: read\n"));
$is('secret', Verdict::Split, $job($head, $read, extra: "    env:\n      K: \${{ secrets.KEY }}\n"));
$is('secret in brackets', Verdict::Split, $job($head, $read, extra: "    env:\n      K: \${{ secrets['KEY'] }}\n"));
$is('workflow env secret', Verdict::Split, $job($head, $read . "env:\n  K: \${{ secrets.KEY }}\n"));
$is('GITHUB_TOKEN alone', Verdict::Switch, $job($head, $read, extra: "    env:\n      K: \${{ secrets.GITHUB_TOKEN }}\n"));
$is('injection in run', Verdict::Fix, $job('      - run: echo "${{ github.event.pull_request.title }}"'));
$is('injection in script', Verdict::Fix, $job("      - uses: actions/github-script@v8\n        with:\n          script: core.info('\${{ github.head_ref }}')"));
$is('safe env', Verdict::Allow, $job("      - run: echo \"\$T\"\n        env:\n          T: \${{ github.event.pull_request.title }}"));
$is('reusable', Verdict::Check, (new WorkflowAudit())->audit("on: pull_request_target\njobs:\n  a:\n    uses: ./.github/workflows/b.yml\n    secrets: inherit\n")['a']);
echo $failed ? "$failed failed\n" : "All passed\n";
exit($failed ? 1 : 0);
