"""Remove byte-identical CSV data rows while preserving the first occurrence."""

from __future__ import annotations

import argparse
import csv
import os
from pathlib import Path
import shutil
import tempfile


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("backup_path", type=Path)
    parser.add_argument("--staged-output", type=Path, default=None)
    args = parser.parse_args()

    source = args.csv_path.resolve(strict=True)
    backup = args.backup_path.resolve(strict=False)
    if backup.exists() and args.staged_output is None:
        raise FileExistsError(f"backup already exists: {backup}")
    if source.parent != backup.parent:
        raise ValueError("backup must be created beside the source CSV")

    original = source.read_bytes()
    lines = original.splitlines(keepends=True)
    if not lines:
        raise ValueError("CSV is empty")
    header, body = lines[0], lines[1:]
    seen: set[bytes] = set()
    kept: list[bytes] = []
    for line in body:
        key = line.rstrip(b"\r\n")
        if key in seen:
            continue
        seen.add(key)
        kept.append(line)
    removed = len(body) - len(kept)
    if removed <= 0:
        raise ValueError("no exact duplicate rows found")

    if args.staged_output is not None:
        staged = args.staged_output.resolve(strict=False)
        staged.parent.mkdir(parents=True, exist_ok=True)
        staged.write_bytes(header + b"".join(kept))
        with staged.open("r", encoding="utf-8-sig", newline="") as stream:
            parsed = list(csv.reader(stream))
        if len(parsed) != len(kept) + 1:
            staged.unlink(missing_ok=True)
            raise RuntimeError("staged row-count validation failed")
        print(f"removed={removed} remaining={len(kept)} staged={staged}")
        return

    shutil.copy2(source, backup)
    fd, temp_name = tempfile.mkstemp(prefix=source.stem + "_dedup_", suffix=".tmp", dir=source.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(header)
            stream.writelines(kept)
        with open(temp_name, "r", encoding="utf-8-sig", newline="") as stream:
            parsed = list(csv.reader(stream))
        if len(parsed) != len(kept) + 1:
            raise RuntimeError("row-count validation failed before replacement")
        os.replace(temp_name, source)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)
    print(f"removed={removed} remaining={len(kept)} backup={backup}")


if __name__ == "__main__":
    main()
