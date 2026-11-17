"""Run Dymola translation/simulation checks for the independent CFT model."""

from __future__ import annotations

from pathlib import Path

from dymola.dymola_interface import DymolaInterface


ROOT = Path(__file__).resolve().parents[1]
MODEL = "TRANSFORM.Marviken_CFT.Examples.CFT24MeasuredFlow"


def main() -> int:
    dymola = DymolaInterface(
        dymolapath=r"D:\software\Dymola\bin64\Dymola.exe",
        showwindow=False,
    )
    try:
        opened = dymola.openModel(str(ROOT / "package.mo"))
        print(f"openModel={opened}")
        checked = dymola.checkModel(MODEL)
        print(f"checkModel={checked}")
        if not checked:
            print(dymola.getLastErrorLog())
            return 2
        simulated = dymola.simulateModel(
            MODEL,
            startTime=0.0,
            stopTime=54.0,
            numberOfIntervals=1080,
            method="Dassl",
            tolerance=1.0e-6,
            resultFile=str(ROOT / "Marviken_CFT" / "CFT24MeasuredFlow"),
        )
        print(f"simulateModel={simulated}")
        if not simulated:
            print(dymola.getLastErrorLog())
            return 3
        return 0
    finally:
        dymola.close()


if __name__ == "__main__":
    raise SystemExit(main())
