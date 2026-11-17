import json
import os
import struct
import sys
import time


def latest_time(path):
    with open(path, "rb") as f:
        for _ in range(8):
            raw = f.read(20)
            if len(raw) != 20:
                return None
            mopt, rows, cols, imag, name_len = struct.unpack("<5i", raw)
            name = f.read(name_len).rstrip(b"\0").decode("ascii")
            precision = (mopt // 10) % 10
            size = {0: 8, 1: 4, 2: 4, 3: 2, 4: 2, 5: 1}[precision]
            offset = f.tell()
            if name == "data_2":
                if cols < 1:
                    return None
                f.seek(offset + (cols - 1) * rows * size)
                return struct.unpack("<f" if size == 4 else "<d", f.read(size))[0]
            f.seek(rows * cols * (2 if imag else 1) * size, 1)
    return None


path, output = sys.argv[1:3]
milestones = [400, 450, 470, 480, 490, 495, 500, 510, 520]
reached = {}
t0 = float(sys.argv[3]) if len(sys.argv) > 3 else time.time()
last_progress_wall = t0
last_value = -1.0
while True:
    if os.path.exists(path):
        try:
            value = latest_time(path)
        except (OSError, EOFError, struct.error, UnicodeDecodeError):
            value = None
        if value is not None:
            if value > last_value + 1e-6:
                last_value = value
                last_progress_wall = time.time()
            for target in milestones:
                if value >= target and str(target) not in reached:
                    reached[str(target)] = time.time() - t0
            with open(output, "w", encoding="utf-8") as f:
                json.dump({"last_accepted": last_value, "wall_elapsed": time.time()-t0,
                           "milestones": reached}, f, indent=2)
            if value >= 520:
                break
            if value >= 470 and time.time() - last_progress_wall > 300:
                break
    if time.time() - t0 > 900:
        break
    time.sleep(1)
