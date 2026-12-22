# Auditing `pull_request_target` in PHP

Code of an article proposed to PHP Architect magazine. The text is not published here, so that the magazine can have it first.

- `listings/audit.php <directory>` reads `.github/workflows` and gives one verdict per job: split, fix, check, review or switch.
- `listings/tests.yml` and `listings/comment.yml` post a coverage comment on pull requests from forks without `pull_request_target`.

```
cd listings && composer install
php audit.php ../tests/workflows
php ../tests/run.php
```

Not tested yet: the two workflows on a real pull request from a fork.
