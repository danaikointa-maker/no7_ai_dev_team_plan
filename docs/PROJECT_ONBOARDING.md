# Project onboarding (read-only)

Onboarding in this phase is deliberately read-only. Nothing is cloned, checked out, written, or
executed, and no repository content is sent to a model. The API, workers, and dashboard do not call
these helpers yet; they exist so an approved pilot project can be inspected and described safely.

## Manifest

An approved project carries `.no7/project.yaml`, validated against
[`config/project-manifest.schema.json`](../config/project-manifest.schema.json). See
[`examples/project-manifest.yaml`](../examples/project-manifest.yaml) for a complete example.

The validator enforces:

- strict fields — unknown keys are rejected;
- `version: 1`;
- an HTTPS `project.repository_url` without credentials, query or fragment;
- relative `paths.source` / `paths.worktree_root` values: no absolute paths, drive letters, backslashes
  or `..` traversal, and the resolved source must stay inside the repository;
- `execution.shell_default` and `execution.production_deploy` must stay `deny`;
- at most 20 test commands, each a non-blank string of at most 200 characters;
- bounded `resources.max_parallel_tasks` (1–32) and `resources.max_run_minutes` (1–480);
- a 32 KiB manifest size limit and refusal of symlinked manifest files.

Declared test commands are reported as data only. They are never executed during onboarding.

## Read-only inspection

```sh
PYTHONPATH=apps/api .venv/bin/python scripts/onboard_project.py --repository /path/to/approved/repo
```

The report contains:

```json
{
  "manifest": null,
  "read_only": true,
  "report_version": 1,
  "repository": {
    "ecosystems": ["node", "python"],
    "has_git_metadata": true,
    "has_project_manifest": false
  }
}
```

The shape is a contract for operator scripts: the top level is exactly `report_version`, `read_only`,
`repository` and `manifest`, and `repository` is exactly `ecosystems`, `has_git_metadata` and
`has_project_manifest`. Changing either set means bumping `report_version`; a test asserts both key sets so
the change cannot happen by accident. Add `--compact` to print the same report as one JSON line.

Inspection only checks whether well-known build files exist (`pyproject.toml`, `requirements.txt`,
`setup.py`, `package.json`, `go.mod`, `Cargo.toml`). It does not read source files, secret files,
or file contents, and tests assert the repository tree is byte-for-byte unchanged afterwards.

## Boundary

- No real project has been onboarded. This requires an approved pilot repository and path (backlog
  item D-05) plus operator confirmation.
- No feature branch, worktree, clone, or `AGENTS.md` bootstrap is generated yet.
- Framework detection is marker-file presence only; it is not a build or dependency analysis.
