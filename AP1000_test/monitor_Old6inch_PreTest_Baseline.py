import json
import os
import struct
import sys
import time


def latest_time(path):
    with open(path, "rb") as stream:
        for _ in range(8):
            raw = stream.read(20)
            if len(raw) != 20:
                return None
            mopt, rows, cols, imag, name_len = struct.unpack("<5i", raw)
            name = stream.read(name_len).rstrip(b"\0").decode("ascii")
            precision = (mopt // 10) % 10
            size = {0: 8, 1: 4, 2: 4, 3: 2, 4: 2, 5: 1}[precision]
            offset = stream.tell()
            if name == "data_2":
                if cols < 1:
                    return None
                stream.seek(offset + (cols - 1) * rows * size)
                return struct.unpack("<f" if size == 4 else "<d", stream.read(size))[0]
            stream.seek(rows * cols * (2 if imag else 1) * size, 1)
    return None


result_path, status_path = sys.argv[1:3]
start_wall = float(sys.argv[3]) if len(sys.argv) > 3 else time.time()
milestones = [400, 800, 900, 1000, 1050, 1100, 1150, 1200, 1225, 1250,
              1275, 1300, 1350, 1400, 1500, 1600, 1800, 2000]
reached = {}
last_progress_wall = start_wall
last_value = -1.0

while True:
    if os.path.exists(result_path):
        try:
            value = latest_time(result_path)
        except (OSError, EOFError, struct.error, UnicodeDecodeError):
            value = None
        if value is not None:
            now = time.time()
            if value > last_value + 1e-6:
                last_value = value
                last_progress_wall = now
            for target in milestones:
                if value >= target and str(target) not in reached:
                    reached[str(target)] = now - start_wall
            with open(status_path, "w", encoding="utf-8") as stream:
                json.dump(
                    {
                        "last_accepted": last_value,
                        "wall_elapsed": now - start_wall,
                        "no_progress_wall": now - last_progress_wall,
                        "milestones": reached,
                    },
                    stream,
                    indent=2,
                )
            if value >= 2000:
                break
            if value >= 400 and now - last_progress_wall >= 300:
                break
    if time.time() - start_wall >= 10800:
        break
    time.sleep(1)
