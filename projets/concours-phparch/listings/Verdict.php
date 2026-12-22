<?php
declare(strict_types=1);

enum Verdict: string
{
   case Split = 'SPLIT: untrusted code next to a token';
   case Fix = 'FIX: script injection';
   case Check = 'CHECK: read the workflow it calls';
   case Allow = 'REVIEW: allow it if every action is safe';
   case Switch = 'SWITCH: pull_request is enough';
}
