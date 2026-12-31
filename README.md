# csv-rowcheck

CSV problems can sit unnoticed until a downstream job breaks. csv-rowcheck catches duplicate headers, blank header names, and inconsistent row widths before that happens. It reads local files and leaves them unchanged.

`csv-rowcheck` is a small, dependency-free command-line checker for local CSV files. It reports the physical line where each problematic CSV record begins, including correctly handling quoted fields that span multiple lines.

## Checks performed

- Duplicate header names (exact, case-sensitive matches).
- Blank header names, including names containing only whitespace.
- Data records whose number of fields differs from the header width.
- Malformed CSV input, reported as an error with a line number.

An empty file is reported as missing a header row. A header record with zero fields is reported as having no columns. The checker is read-only: it does not repair, rewrite, or upload files, and it makes no network requests.

## Install

Requires Python 3.10 or newer. Install from a local checkout with pip:

```sh
python -m pip install .
```

The package has no runtime dependencies. The standard Python packaging backend is used for installation.

## Usage

```sh
csv-rowcheck path/to/data.csv
```

A valid file prints an `OK` message and exits with status `0`. Any detected issue is printed to standard error with the file path and physical line number, and the command exits with status `1`. For example:

```text
records.csv:1: duplicate header 'id' in column 3 (first seen in column 1)
records.csv:5: row has 2 fields; expected 3
```

You can also run the module directly from a checkout:

```sh
python src/csv_rowcheck.py path/to/data.csv
```

## Tests

The tests use only Python's standard library:

```sh
python -m unittest discover -s tests -v
```

## License

MIT. See [LICENSE](LICENSE).
