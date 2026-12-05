# Hermes Skills

Snapshot seluruh skill Hermes Agent (folder `~/.hermes/skills/`), 409 skill unik
(duplikat kategori sudah didedupe berdasarkan `name`).

Setiap skill = satu folder berisi `SKILL.md` (frontmatter `name` + `description`),
plus aset/script pendukung di dalam folder-nya.

## Install ke Hermes

```bash
git clone <repo-url>
cp -r <repo-dir>/skills/* ~/.hermes/skills/
```

Atau per-skill:

```bash
cp -r <repo-dir>/skills/<nama-skill> ~/.hermes/skills/
```

Restart Hermes / reload skill setelah salin. `skills_list` akan menampilkan
skill yang ke-index. Hanya folder `skills/` di root repo ini yang dipakai;
`node_modules`, `.git`, `__pycache__` di-exclude.
