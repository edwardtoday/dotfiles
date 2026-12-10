# Custom CLI Tools

This file lists custom tools created to assist with development and automation tasks.

## pdfextract
**Location:** `~/.bin/pdfextract`
**Description:** Extracts specific pages or page ranges from a PDF file.
**Usage:** `pdfextract <input_file> <pages> <output_file>`
**Example:** `pdfextract input.pdf 1-5,8,10-12 output.pdf`
**Implementation:** Bash wrapper that runs the versioned repo script `~/.bin/pdfextract-core.py`, with a dedicated virtual environment bootstrapped under `~/.local/share/pdf_extract_tool/venv` on first use.

## describe-image
**Location:** `~/.bin/describe-image`
**Description:** Uses a local Ollama multimodal model to describe images and output Markdown (single image or batch directory).
**Usage:**
- `describe-image <image_file>`
- `describe-image --dir <directory>`
**Example:**
- `describe-image 路线.jpg`
- `describe-image --dir 1.8 --limit 3`
**Notes:**
- Requires `ollama` to be installed and the service running (e.g. `ollama serve`).
- Default model is `qwen3-vl:8b`; if you override `--model`, the exact model name is used, and missing models should be pulled with `ollama pull <model>`.
**Benchmarking:** For more stable speed comparisons across machines, use `--seed 1 --temperature 0 --num-predict 512` to reduce randomness.
**Tip:** Use `--quiet` when benchmarking to avoid printing long model output.
**Implementation:** Single-file Python CLI (stdlib only) that calls Ollama HTTP API and writes `image-description.md` under `--dir` by default.

## shell-startup-smoke-check
**Location:** `~/.bin/shell-startup-smoke-check`
**Description:** Verifies `zsh -ilc`, `zsh -ic`, and `bash -lc` load `SR_BASE_URL`, `set3161`, `awsus`, and `co` under a sanitized environment.
**Usage:** `shell-startup-smoke-check`
**Example:** `shell-startup-smoke-check`
**Implementation:** Bash CLI with a companion fixture test script at `bin/test-shell-startup-smoke-check`.

## codex-doctor
**Location:** `~/.bin/codex-doctor`
**Description:** Checks the local Codex environment, including `~/.codex/config.toml`, key feature flags, custom skills, MCP server command paths, and supporting `AGENTS` files.
**Usage:** `codex-doctor [--verbose]`
**Example:** `codex-doctor --verbose`
**Implementation:** Bash CLI with a companion fixture test script at `bin/test-codex-doctor`.

## codex-tmp
**Location:** `~/.bin/codex-tmp`
**Description:** Background retention for `~/.codex/tmp`: idle ordinary files and directories enter a seven-day quarantine; dirty/local-only Git, active processes, current leases, and explicit holds remain protected. The current retention policy and recovery instructions are in [docs/codex-tmp-retention.md](../docs/codex-tmp-retention.md).

**Ordinary interface:**
- `codex-tmp status`: actual tmp/quarantine sizes, last background progress, cursor and largest observed blockers.
- `codex-tmp maintenance --dry-run`: preview the next bounded batch without changing task contents or advancing the cursor.
- `codex-tmp restore <quarantine-id-or-task-name>`: recover a directory or loose file; refuses an occupied destination.
- `codex-tmp hold <task> --until ISO-8601 --reason TEXT`: retain a managed task for a bounded exception.
- `codex-tmp inspect [task]`: detailed content/reuse diagnosis.

**Background operation:** `maintenance_mode=retention` selects the timer-driven policy. It discovers both unmanaged and previously managed content directly, without automatic adoption, completion gates, session hooks or capacity admission. A persistent cursor rotates past blocked entries. Verified untracked `node_modules` and Cargo outputs can be reclaimed after the output inactivity interval independently of dirty source elsewhere. Ordinary content waits for the configured idle period and then a full seven-day quarantine. Symlink-only package link farms remain protected from output cleanup. Whole-workspace removal still requires clean, remotely recoverable Git and no process/FD use. The full retention fingerprint includes build/scratch/Git subtrees and nested manifests; only its own root metadata is excluded.

**Compatibility:** Earlier lifecycle, explicit recommendation cleanup, compaction, scratch and recovery-package commands remain available for existing state/repair. The timer does not adopt or purge legacy quarantine/recovery objects. `maintenance_mode=legacy` retains the old dispatcher for controlled rollback; do not run concurrent writers. Runtime audit and progress live in private `~/.local/state/codex-tmp`; quarantine lives in `~/.local/share/codex-tmp/quarantine`.

**Verification:** Standard-library Python; `python3 -m unittest discover -s tests -p 'test_codex_tmp*.py'`. The LaunchAgent uses the user HOME through a portable shell entrypoint, not an unresolved install placeholder. Logs rotate at 1 MiB.

## tm-exclude-dev-artifacts
**Location:** `~/.bin/tm-exclude-dev-artifacts`
**Description:** Finds reproducible package-manager installations and caches, Xcode/MacTeX trees, `node_modules`, conventionally named Python virtual environments, and Rust `target` directories, then manages fixed-path Time Machine exclusions. Rebuild instructions and manifests are in `docs/environment-rebuild.md` and `docs/rebuild/`.
**Usage:** `tm-exclude-dev-artifacts [--dry-run|--apply|--remove] [--root PATH ...]`
**Example:** `tm-exclude-dev-artifacts --apply`
**Notes:** Dry-run is the default. Use `--remove` to roll back matching exclusions. The default scan roots are `~/git` and `~/git-sansi`.
**Implementation:** Bash CLI with a companion fixture test script at `bin/test-tm-exclude-dev-artifacts`.
