# Stage 1 demonstration

| Instruction | Input | Stage | Duration (ms) |
|---|---|---|---|
| 1 | examples/red_square.gif | completed | 266 |
| 2 | examples/blue_circle.gif | completed | 250 |
| 3 | examples/green_triangle.gif | completed | 217 |

All PNG files were verified using Pillow.
Image dimensions and RGB pixels match the first GIF frame.

## Execution journal

```text
2026-12-15 09:33:54,569 | PID=17328 | INFO | Background process started: PID=17328, interval=0.1
2026-12-15 09:34:53,882 | PID=13372 | INFO | Instruction 1: saved to database, stage=pending
2026-12-15 09:34:53,919 | PID=13372 | INFO | Instruction 2: saved to database, stage=pending
2026-12-15 09:34:53,949 | PID=13372 | INFO | Instruction 3: saved to database, stage=pending
2026-12-15 09:34:54,650 | PID=17328 | INFO | Found 3 instructions, triggered=1797316494
2026-12-15 09:34:54,650 | PID=17328 | INFO | Instruction 1: execution started
2026-12-15 09:34:54,650 | PID=17328 | INFO | Instruction 1: CLI started, argument=examples/red_square.gif
2026-12-15 09:34:54,908 | PID=17328 | INFO | Instruction 1: CLI finished, result=<PROJECT_ROOT>\output\instruction_1_completion_1797316494650826500.png
2026-12-15 09:34:54,917 | PID=17328 | INFO | Instruction 1: Completion 1 saved, stage=completed, duration=266 ms
2026-12-15 09:34:54,917 | PID=17328 | INFO | Instruction 2: execution started
2026-12-15 09:34:54,917 | PID=17328 | INFO | Instruction 2: CLI started, argument=examples/blue_circle.gif
2026-12-15 09:34:55,166 | PID=17328 | INFO | Instruction 2: CLI finished, result=<PROJECT_ROOT>\output\instruction_2_completion_1797316494917711700.png
2026-12-15 09:34:55,185 | PID=17328 | INFO | Instruction 2: Completion 2 saved, stage=completed, duration=250 ms
2026-12-15 09:34:55,185 | PID=17328 | INFO | Instruction 3: execution started
2026-12-15 09:34:55,185 | PID=17328 | INFO | Instruction 3: CLI started, argument=examples/green_triangle.gif
2026-12-15 09:34:55,403 | PID=17328 | INFO | Instruction 3: CLI finished, result=<PROJECT_ROOT>\output\instruction_3_completion_1797316495185400200.png
2026-12-15 09:34:55,412 | PID=17328 | INFO | Instruction 3: Completion 3 saved, stage=completed, duration=217 ms
2026-12-15 09:34:55,412 | PID=17328 | INFO | Batch completed: checked=1797316494
```
