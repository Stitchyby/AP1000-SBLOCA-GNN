"""Import the frozen H1 MLP parameters into the TRANSFORM package namespace."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
SOURCE_ROOT = Path(r"D:\TRANSFORM_Codex\HF\H1970_HYD_MLP")
SOURCE_PACKAGE = SOURCE_ROOT / "modelica" / "H1970_HYD_MLP_Modelica"
SOURCE_MANIFEST = SOURCE_ROOT / "modelica" / "export_manifest.json"
TARGET_WITHIN = "within TRANSFORM.AP1000_test.H1970_HYD_MLP;"


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def convert(name: str) -> dict[str, str]:
    source = SOURCE_PACKAGE / name
    text = source.read_text(encoding="utf-8")
    old = "within H1970_HYD_MLP_Modelica;"
    if text.count(old) != 1:
        raise RuntimeError(f"unexpected namespace declaration in {source}")
    converted = text.replace(old, TARGET_WITHIN, 1)
    target = HERE / name
    target.write_text(converted, encoding="utf-8", newline="\n")
    return {
        "source": str(source),
        "source_sha256": sha256(source),
        "target": str(target),
        "target_sha256": sha256(target),
    }


def main() -> None:
    manifest = json.loads(SOURCE_MANIFEST.read_text(encoding="utf-8"))
    checkpoint = SOURCE_ROOT / manifest["checkpoint"]
    actual_checkpoint_hash = sha256(checkpoint)
    if actual_checkpoint_hash != manifest["checkpoint_sha256"]:
        raise RuntimeError("frozen checkpoint SHA-256 does not match export manifest")
    files = {name: convert(name) for name in ("Data.mo", "predict.mo")}
    result = {
        "status": "IMPORTED",
        "source_model_version": manifest["model_version"],
        "source_checkpoint": str(checkpoint),
        "source_checkpoint_sha256": actual_checkpoint_hash,
        "namespace": "TRANSFORM.AP1000_test.H1970_HYD_MLP",
        "files": files,
    }
    (HERE / "integrated_source_manifest.json").write_text(
        json.dumps(result, indent=2), encoding="utf-8",
    )
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
