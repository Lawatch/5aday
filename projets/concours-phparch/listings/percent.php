<?php
declare(strict_types=1);

$xml = simplexml_load_file($argv[1] ?? 'clover.xml');
$m = $xml->project->metrics;
$all = (int) $m['statements'];
printf("%.1f\n",
   $all ? 100 * (int) $m['coveredstatements'] / $all : 0);
