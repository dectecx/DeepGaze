# Upstream Sync SOP

This project is based on [matthias-k/DeepGaze](https://github.com/matthias-k/DeepGaze).  
Upstream files such as `deepgaze_pytorch/` **must not be modified manually**; sync them from upstream using this SOP only.

---

## Quick Sync (Model Package Only)

```bash
# 1. Confirm remote is configured
git remote -v
# Should show: upstream  https://github.com/matthias-k/DeepGaze (fetch)

# If not configured:
git remote add upstream https://github.com/matthias-k/DeepGaze

# 2. Fetch latest upstream changes
git fetch upstream

# 3. Review changes in deepgaze_pytorch/
git diff upstream/main -- deepgaze_pytorch/

# 4. If no conflicts, update deepgaze_pytorch/
git checkout upstream/main -- deepgaze_pytorch/

# 5. Sync other upstream files (as needed)
git checkout upstream/main -- hubconf.py setup.py README.md

# 6. Commit
git add deepgaze_pytorch/ hubconf.py
git commit -m "chore: sync deepgaze_pytorch from upstream ($(date +%Y-%m-%d))"
```

---

## Full Diff Check

```bash
# Compare all upstream-related files
git fetch upstream
git diff upstream/main -- deepgaze_pytorch/ hubconf.py setup.py README.md Examples.ipynb train_deepgaze3.ipynb figures/
```

---

## Confirm Custom Files Are Unaffected

The following files are not overwritten by upstream sync (not present in upstream):

- `app/` (entire web application)
- `predict.py`, `predict_batch.py`
- `AGENTS.md`, `UPSTREAM.md`
- `start.bat`, `docker-compose.yml`, `Dockerfile.backend`
- `docs/`, `.cursor/rules/`

---

## If Upstream Changes Conflict with Our Modifications

```bash
# Use 3-way merge (use with caution)
git merge upstream/main --allow-unrelated-histories

# Or merge only a specific directory
git checkout upstream/main -- deepgaze_pytorch/
# Manually resolve conflicts, then git add / git commit
```

---

## Version Tracking

| Date | Synced upstream commit | Notes |
|------|------------------------|-------|
| 2026-06-20 | Initial setup; deepgaze_pytorch/ matches upstream/main | No modifications |
