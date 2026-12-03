"""Show how far the leaf training is. It only reads the log, so it can be closed at any time.

Run from the project root:  python pipeline/leaf_progress.py [--once]
"""
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

LOG = Path(__file__).resolve().parent.parent / "leaf_photos" / "run.log"


def bar(share, width=30):
    n = round(share * width)
    return "[" + "#" * n + "-" * (width - n) + f"] {100 * share:3.0f}%"


def screen():
    text = LOG.read_text(encoding="utf-8", errors="ignore")
    rows = re.findall(r"epoch +(\d+) .*?sugarcane ([\d.]+) cotton ([\d.]+) .*?\| (\d+)s", text)
    done = int(rows[-1][0]) if rows else 0
    rounds = int((re.findall(r"plan: (\d+) rounds", text) or [20])[-1])
    out = ["LEAF TRAINING: cotton and sugarcane", ""]
    if "Error" in text:
        return "\n".join(out + ["It stopped with an error. Ask Claude to look at it."]), True
    if done >= rounds:
        return "\n".join(out + [f"All rounds    {bar(1)}", "", "Training is finished. Next: the final test."]), True
    times = [int(r[3]) for r in rows[-5:]] or [100]
    each = sum(times) / len(times)
    spent = time.time() - LOG.stat().st_mtime
    part = min(spent / each, 0.95)
    left = max((rounds - done - part) * each, 30)
    out += [f"All rounds    {bar((done + part) / rounds)}   {done} of {rounds} finished",
            f"This round    {bar(part)}   about, round {done + 1}", "",
            f"Time left     about {left / 60:.0f} minutes, ready around {datetime.now() + timedelta(seconds=left):%I:%M %p}",
            f"One round     about {each / 60:.1f} minutes, with rests"]
    if spent > 3 * each + 120:
        out.append("No round has finished for a while. It may have stopped, so ask Claude to check.")
    if rows:
        out += ["", f"Practice score after round {done}: cotton {100 * float(rows[-1][2]):.0f}%, sugarcane {100 * float(rows[-1][1]):.0f}%"]
    try:
        heat = subprocess.run(["nvidia-smi", "--query-gpu=temperature.gpu", "--format=csv,noheader"], capture_output=True, text=True).stdout.strip()
        out.append(f"Graphics card: {float(heat.split()[0]):.0f} C")
    except (OSError, ValueError, IndexError):
        pass
    return "\n".join(out + ["", "Close this with Ctrl+C. The training goes on."]), False


if __name__ == "__main__":
    try:
        while True:
            text, end = screen()
            print(text if "--once" in sys.argv else "\033[2J\033[H" + text, flush=True)
            if end or "--once" in sys.argv:
                break
            time.sleep(10)
    except KeyboardInterrupt:
        pass
