# World's Worst Alarm Clock: Wake the Cat

[![make.fun · u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3.svg)](https://make.fun/bounty/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)
[![rank](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/WaterRainCat/worst-alarm-clock-cat/rank.svg)](https://make.fun/bounty/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)
[![reward](https://make.fun/badge/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3/WaterRainCat/worst-alarm-clock-cat/reward.svg)](https://make.fun/bounty/u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3?utm_source=github&utm_medium=readme&utm_campaign=u-kiencx-world-s-worst-alarm-clock-wake-the-cat-9ad66ac3)

A tiny red alarm clock is having the worst morning of its life: one bell has
already shaken loose onto the floor, sweat is flying, and it is hauling on
the blanket with everything it has. The enormous orange cat curled on the
cushion — drool bubble, rosy cheeks, paw draped over the blanket — has not
noticed a thing.

`main.py` draws the scene with a small pure-standard-library rasterizer
(supersampled ellipses, polygons, arcs and curves, PNG encoded via zlib) and
writes one caption-free 1024×1024 PNG. No text, letters, or numbers appear
anywhere in the picture — the dial has tick marks only.

## Run

```bash
python3 main.py                 # writes /output/entry.png
OUTPUT_PATH=entry.png python3 main.py
```

Requires only Python 3 (standard library). Output is deterministic.
