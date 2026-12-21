# vendor/

Engine sources from public Apache-2.0 Kaggle work, kept here so the core optimization drivers
can be built without re-downloading public datasets. See `../NOTICE.md` for sources/licenses.

Build everything (inside WSL/Linux):

```bash
bash scripts/build_linux.sh
```

Outputs go to `bin_linux/`: `anneal` (slow-cooling), `lns`, `triwalk`, `hyperwalk`, `rb_wrs`.
