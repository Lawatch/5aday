<?php
declare(strict_types=1);

use Symfony\Component\Yaml\Yaml;

final class WorkflowAudit
{
   // Text the pull request author controls.
   private const INJECTION =
      '/\$\{\{[^}]*(github\.head_ref|'
      . 'github\.event\.pull_request\.(title|body|'
      . 'head\.(ref|label)))/';

   // Any computed ref, unless it names the base branch.
   private const HEAD_REF =
      '~refs/pull/|\$\{\{(?!\s*github\.'
      . '(base_ref|event\.pull_request\.base\.))~';

   private const HEAD_GIT =
      '~gh pr checkout|git (fetch|pull|'
      . 'clone|checkout|switch)\b.*(pull/|head[._])~i';

   private const SECRET =
      '/secrets\s*(\.|\[\s*[\'"])(?!GITHUB_TOKEN\b)/';

   /** @return array<string, Verdict> one verdict per job */
   public function audit(string $yaml): array
   {
      $flow = Yaml::parse($yaml);
      $on = $flow['on'] ?? [];
      $events = is_array($on) && !array_is_list($on)
         ? array_keys($on) : (array) $on;
      if (!in_array('pull_request_target', $events, true)) {
         return [];
      }
      return array_map(
         fn(array $job) => $this->judge($job, $flow),
         $flow['jobs'] ?? []
      );
   }

   private function judge(array $job, array $flow): Verdict
   {
      if (isset($job['uses'])) {
         return Verdict::Check;
      }
      $privileged = $this->canWrite(
         $job['permissions'] ?? $flow['permissions'] ?? null
      ) || preg_match(self::SECRET, $this->text(
         [$job, $flow['env'] ?? []]
      ));
      if (!$privileged) {
         return Verdict::Switch;
      }
      $steps = $job['steps'] ?? [];
      if (array_filter($steps, $this->fetchesHead(...))) {
         return Verdict::Split;
      }
      foreach ($steps as $step) {
         $code = ($step['run'] ?? '')
            . ($step['with']['script'] ?? '');
         if (preg_match(self::INJECTION, $code)) {
            return Verdict::Fix;
         }
      }
      return Verdict::Allow;
   }

   private function canWrite(
      string|array|null $granted
   ): bool
   {
      // No key: repository settings decide. Assume write.
      return $granted === null || $granted === 'write-all'
         || in_array('write', (array) $granted, true);
   }

   private function fetchesHead(array $step): bool
   {
      $with = $step['with'] ?? [];
      $ref = ($with['ref'] ?? '') . ' '
         . ($with['repository'] ?? '');
      return preg_match(self::HEAD_REF, $ref)
         || preg_match(self::HEAD_GIT, $step['run'] ?? '');
   }

   private function text(array $part): string
   {
      return json_encode($part, JSON_UNESCAPED_SLASHES
         | JSON_THROW_ON_ERROR);
   }
}
