# Contributing

Bug reports and pull requests are welcome. The most useful report is a small pair of made-up files, one before and one after, that gives the wrong answer. Please don't attach real data.

```bash
python -m pip install -e ".[dev]"
pytest
ruff check .
```

Please add a test for every fix. The tool has no runtime dependencies, and we want to keep it that way.
