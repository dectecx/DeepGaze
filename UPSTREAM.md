# Upstream Source

This project is forked from [matthias-k/DeepGaze](https://github.com/matthias-k/DeepGaze) (PyTorch DeepGaze model implementation).

---

## Upstream Files (Do Not Modify Manually)

The following files come directly from upstream and should not be modified manually. To update them, use the SOP below to sync from upstream.

| Path | Description |
|------|-------------|
| `deepgaze_pytorch/` | Core model package (DeepGaze I/IIE/III/MSDB) |
| `hubconf.py` | PyTorch Hub entry point |
| `setup.py` | Package installation configuration |
| `README.md` | Official English documentation |
| `Examples.ipynb` | Official usage example notebook |
| `train_deepgaze3.ipynb` | DeepGaze III training notebook |
| `figures/` | README image assets |

---

## Custom Files Added by Us

| Path | Description |
|------|-------------|
| `app/` | Web application (FastAPI backend + Vue 3 frontend) |
| `predict.py` | Single-image CLI inference tool |
| `predict_batch.py` | Batch image CLI inference tool |
| `start.bat` | Windows one-click startup script |
| `docker-compose.yml` | Containerized deployment |
| `Dockerfile.backend` | Backend Docker image |
| `AGENTS.md` | AI agent guidelines |
| `UPSTREAM.md` | This file |
| `docs/` | Project technical documentation |
| `.cursor/rules/` | Cursor IDE rules |

---

## SOP for Syncing from Upstream

```bash
# 1. Check current state
git remote -v   # Should show upstream https://github.com/matthias-k/DeepGaze

# 2. Fetch latest upstream changes
git fetch upstream

# 3. Compare diffs (see what changed)
git diff upstream/main -- deepgaze_pytorch/
git diff upstream/main -- hubconf.py setup.py

# 4. Selectively update a specific directory (safest)
git checkout upstream/main -- deepgaze_pytorch/

# 5. Or merge entire upstream (use with caution)
git merge upstream/main --allow-unrelated-histories
```

See [docs/upstream-sync.md](docs/upstream-sync.md) for details.

---

## When You Must Modify Upstream Files

In rare cases where upstream files must be modified:

1. Add a marker at the top of the file:
   ```python
   # [CUSTOM MODIFICATION] reason: <description> date: YYYY-MM-DD
   ```
2. Record it in the "Modified Upstream Files" section of this file

---

## Modified Upstream Files

> Currently no modifications. `deepgaze_pytorch/` matches upstream/main exactly (last verified: 2026-06-20).
