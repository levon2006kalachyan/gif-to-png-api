# Stage 2 demonstration

Asynchronous HTTP API client using Server-Sent Events.

## Implementation

- APIClient.execute_async creates an instruction.
- The client connects to GET /api/instruction-events/{id}.
- The server sends status events using text/event-stream.
- The client waits for a terminal status.
- The completed task returns its Completion record.
- The background process executes tasks sequentially.

## Verified conversion results

| ID | Input | Tags | Stage | Duration (ms) |
|---|---|---|---|---|
| 4 | examples/red_square.gif | stage-2 | completed | 203 |
| 5 | examples/blue_circle.gif | stage-2 | completed | 202 |
| 6 | examples/green_triangle.gif | stage-2 | completed | 202 |
| 7 | examples/red_square.gif | sse-demo | completed | 250 |

All PNG files were verified using Pillow.
Image dimensions and RGB pixels match the first GIF frame.

## Observed SSE status transition

```text
Instruction: 7
Event: status
Stage: pending

Event: status
Stage: completed
SSE stream finished
```

The concurrent client demonstration completed in 4.88 seconds.

## Regression testing

52 tests passed in 42.89 seconds.
