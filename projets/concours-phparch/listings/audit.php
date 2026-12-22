<?php
declare(strict_types=1);

require __DIR__ . '/vendor/autoload.php';

$dir = ($argv[1] ?? '.') . '/.github/workflows';
$files = glob("$dir/*.{yml,yaml}", GLOB_BRACE) ?: [];
$unsafe = false;

foreach ($files as $file) {
   $jobs = (new WorkflowAudit())
      ->audit(file_get_contents($file));
   foreach ($jobs as $name => $verdict) {
      printf("%-16s %-8s %s\n",
         basename($file), $name, $verdict->value);
      $unsafe = $unsafe
         || $verdict === Verdict::Split
         || $verdict === Verdict::Fix;
   }
}
exit($unsafe ? 1 : 0);
