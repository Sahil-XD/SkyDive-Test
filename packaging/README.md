# Packaging

`requirements.txt` is what Ishara needs, and `requirements-build.txt` adds what builds `Ishara.exe`. Every package has a
fixed version and the checksums of its files, so what people download is made from exactly what was tested. To update
them after changing `pyproject.toml`:

```
uv pip compile pyproject.toml --python-platform x86_64-pc-windows-msvc --python-version 3.11 --generate-hashes --custom-compile-command packaging/README.md -o packaging/requirements.txt
uv pip compile pyproject.toml packaging/build.in --python-platform x86_64-pc-windows-msvc --python-version 3.11 --generate-hashes --custom-compile-command packaging/README.md -o packaging/requirements-build.txt
```
