# Architecture

## Research objective

Iris investigates application-agnostic assistance grounded in screen images,
pointer context, user speech, and selective in-session history. It separates
observation, proposal, approval, execution and post-action verification. The
prototype uses pretrained vision-language models, not a newly trained detector.

```mermaid
flowchart TD
  U[User consent and task] --> D[Native Tkinter desktop]
  D --> S[Screen capture and frame comparison]
  D --> V[Local Vosk voice recognition]
  V --> Q[Question and pointer location]
  S --> F[Full screen and optional cursor crop]
  Q --> F
  H[Bounded session memory] --> M[Vision-language model]
  F --> M
  M --> P[Structured report and uncertainty]
  P --> H
  P --> O[Issue bubble and highlight]
  P --> R[Validated action proposal]
  R --> A{Explicit approval}
  A -->|No| C[Cancel without changes]
  A -->|Yes| W[Windows UI Automation]
  W --> B[Blue visual cursor and STOP]
  W --> T[Reinspect visible outcome]
  T --> M
  X[Recording and optional audio] --> Y[FFmpeg sampling and transcription]
  Y --> Z[Timeline and recording analysis]
```

## Implementation map

| Module | Responsibility |
|---|---|
| desktop.py | Native UI, capture scheduling, masking, model request, review, verification |
| src/pipeline.py | Recording extraction, timestamps, sampling and alignment |
| src/agent.py | Recording preprocessing, audio transcription, model reports and follow-up |
| app.py | Original Streamlit recording interface |
| src/visual_focus.py | Logical-to-image coordinates and cursor crop |
| src/desktop_overlay.py | Bubble, Windows click-through highlight and blue cursor |
| src/context_memory.py | Bounded derived events, task inference, goal and recurrence |
| src/voice.py | Vosk recognition, wake phrase, half-duplex speech |
| src/interaction_flow.py | Offer and explicit approval parsing |
| src/computer_use.py | Model plans, structural validation and bounded execution |
| src/window_actions.py | Target window checks and direct accessibility patterns |
| src/capture_permission.py | Revocable per-grant API access |
| src/mcp_server.py | Standalone preview only |
| skills/ | Project-owned procedural prompts |

The live watcher compares downsampled grayscale frames and periodically
rechecks unchanged content. A model returns normalized region coordinates.
Cursor-based questions include a full image and, when possible, a crop.
No screenshot text is treated as an instruction. Local syntax checking is
performed on AI-transcribed Python; it is not proof about the source file.

Session memory retains up to 48 derived events by default. Recall excludes
events older than 12 hours; the 20-minute window is specifically for recurrence.
A recurrence requires evidence of a clear interval without the issue in the
same identified application. It is heuristic, not complete event tracking.

The action planner permits accessible-control selection/invocation, waits,
and complete field replacement using click, semantic ctrl+a, then type.
The runtime checks target window identity and bounds and revalidates plans.
The physical mouse is not moved by the backend; the blue marker is visual.
The native GUI remains the execution path. MCP preview cannot execute.
