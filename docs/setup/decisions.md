# Setup decisions

Calls made while executing `prompts/04-build-stack-and-pull-data.md` without the grill-me interview. Each one is cheap to reverse. Newest at the bottom.

| # | Date | Decision | Why | How to reverse |
|---|---|---|---|---|
| 1 | 2026-12-02 | Branch `demo-stack-setup` cut from `claude/specialist-models-tech-stack-b3fd6e` (commit a062558), not from `main`. | Research files 10–15 and prompt 04 only exist on that branch. | Rebase onto `main` once that branch merges. |
| 2 | 2026-12-02 | Raw downloads live in `QUANTIFY_DATA_DIR` (default `M:/Coding_Projects/quantify/data`, the main checkout), not in this worktree. Only `data/MANIFEST.md` is tracked here. | This is a session worktree; archiving the session could delete gigabytes of gitignored downloads. | Set `QUANTIFY_DATA_DIR` in `.env` to any folder. |
| 3 | 2026-12-02 | One `pyproject.toml` at the repo root, managed by `uv`, with heavy libraries as extras (`ml`, `parse`, `stats`, `api_backends`). `torch` comes from the PyTorch CUDA 12.6 index. | One Python codebase per [12]. The machine has an RTX 4080 SUPER (16 GB), so the GPU build is worth having. | Drop the `[tool.uv.sources]` block for a CPU-only torch. |
| 4 | 2026-12-02 | Docker Desktop was already installed but not running; it was started, not installed. | Brief allows Docker if installed. | n/a |
| 5 | 2026-12-02 | No Ollama/vLLM backends: Ollama is installed but not running and has no models pulled; pulling a model is left to Michael. | Brief: use Ollama only if already installed; pulling multi-GB weights is a choice. | `ollama pull <model>`, then set `OLLAMA_URL`. |
