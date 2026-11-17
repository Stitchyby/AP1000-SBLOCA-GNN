import csv
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def main():
    rows = []
    for mat in sorted((ROOT / "results_mat").glob("*.mat")):
        case_id = mat.stem
        csv_path = ROOT / "data_csv" / f"{case_id}.csv"
        event_path = ROOT / "events" / f"{case_id}_events.csv"
        rows.append({
            "case_id": case_id,
            "mat_bytes": mat.stat().st_size,
            "mat_sha256": sha256(mat),
            "csv_bytes": csv_path.stat().st_size,
            "csv_sha256": sha256(csv_path),
            "events_bytes": event_path.stat().st_size,
            "events_sha256": sha256(event_path),
        })
    source_paths = [
        ROOT.parent / "AP1000_SmallBreak_LOCA_Final.mo",
        ROOT.parent / "AP1000_SmallBreak_LOCA_Final_CMTFI.mo",
    ]
    with (ROOT / "qa" / "source_sha256.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.writer(out)
        writer.writerow(["file", "bytes", "sha256"])
        for path in source_paths:
            writer.writerow([path.name, path.stat().st_size, sha256(path)])
    fields = ["case_id", "mat_bytes", "mat_sha256", "csv_bytes", "csv_sha256",
              "events_bytes", "events_sha256"]
    with (ROOT / "qa" / "artifact_manifest.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
