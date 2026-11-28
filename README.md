# dockerfile-stage-audit

Static checker for Dockerfile `FROM` stage aliases and `COPY --from` references. It does not invoke Docker, pull images, or execute build steps.

## Requirements

Python 3.11 or newer. Standard library only.

## Usage

```powershell
python dockerfile_audit.py Dockerfile
python dockerfile_audit.py Dockerfile --json
```

Checks duplicate stage aliases and missing numeric or named stage references. A bare unresolved `COPY --from=name` is reported as a likely missing alias; external image sources should include a registry/path component such as `library/image`. This is a focused static check, not a complete Dockerfile parser. Exit codes: 0 valid, 1 findings, 2 unreadable file.

## Tests

```powershell
python -m unittest -v
```

## License

MIT. See [LICENSE](LICENSE).
