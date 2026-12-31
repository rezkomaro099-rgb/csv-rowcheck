"""Detect common structural problems in local CSV files."""

from __future__ import annotations

import argparse
import csv
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


@dataclass(frozen=True)
class Issue:
    """A CSV problem and the physical line where its record begins."""

    line: int
    message: str


def _read_records(reader: Iterable[list[str]], csv_reader: csv.reader) -> Iterable[tuple[int, list[str]]]:
    """Yield each CSV record with its starting physical line number."""
    previous_end_line = 0
    iterator = iter(reader)
    while True:
        start_line = previous_end_line + 1
        try:
            row = next(iterator)
        except StopIteration:
            return
        except csv.Error as exc:
            line = max(csv_reader.line_num, start_line)
            raise _CSVReadError(line, str(exc)) from exc
        yield start_line, row
        previous_end_line = csv_reader.line_num


class _CSVReadError(Exception):
    def __init__(self, line: int, message: str) -> None:
        self.line = line
        self.message = message
        super().__init__(message)


def check_csv(path: str | Path) -> list[Issue]:
    """Return structural issues in *path* without changing the file.

    Header names are compared exactly for duplicates. Names containing only
    whitespace are considered blank. Record line numbers refer to the first
    physical line of each CSV record, including records with quoted newlines.
    """
    issues: list[Issue] = []
    csv_path = Path(path)

    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as stream:
            reader = csv.reader(stream, strict=True)
            records = _read_records(reader, reader)
            try:
                header_line, header = next(records)
            except StopIteration:
                return [Issue(1, "missing header row")]

            if not header:
                issues.append(Issue(header_line, "header has no columns"))

            first_column: dict[str, int] = {}
            for index, name in enumerate(header, start=1):
                if not name.strip():
                    issues.append(Issue(header_line, f"blank header name in column {index}"))
                elif name in first_column:
                    issues.append(
                        Issue(
                            header_line,
                            f"duplicate header {name!r} in column {index} "
                            f"(first seen in column {first_column[name]})",
                        )
                    )
                else:
                    first_column[name] = index

            expected_width = len(header)
            for line, row in records:
                if len(row) != expected_width:
                    issues.append(
                        Issue(
                            line,
                            f"row has {len(row)} fields; expected {expected_width}",
                        )
                    )
    except _CSVReadError as exc:
        issues.append(Issue(exc.line, f"invalid CSV: {exc.message}"))
    except (OSError, UnicodeError, csv.Error) as exc:
        issues.append(Issue(1, f"cannot read CSV: {exc}"))

    return issues


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="csv-rowcheck",
        description="Check a local CSV file for blank or duplicate headers and inconsistent row widths.",
    )
    parser.add_argument("file", type=Path, help="path to a local CSV file")
    return parser


def main(argv: list[str] | None = None) -> int:
    """Run the command-line interface and return its process exit code."""
    args = _build_parser().parse_args(argv)
    issues = check_csv(args.file)
    if issues:
        for issue in issues:
            print(f"{args.file}:{issue.line}: {issue.message}", file=sys.stderr)
        return 1
    print(f"{args.file}: OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
