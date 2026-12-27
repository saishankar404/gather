[Gather](../README.md) / Architecture · [Development](development.md) · [Safety](safety.md)

# Inside Gather

```mermaid
flowchart LR
    UI[SwiftUI views and Canvas] <--> M[GatherModel]
    M <--> B[EngineBridge]
    B <-->|JSON Lines| P[gui_bridge.py]
    CLI[Terminal launchers] --> E[merge.py]
    P --> E
    P --> J[resume.py / SQLite]
    E --> J
    E --> X[ExifTool]
```

[GatherApp.swift](../Gather/GatherApp.swift) owns the window and menu commands. [ContentView.swift](../Gather/ContentView.swift) draws controls and the setup sheet. [PixelGrid.swift](../Gather/PixelGrid.swift) uses SwiftUI Canvas and TimelineView for the 30 × 20 field. [GatherModel.swift](../Gather/GatherModel.swift) maps engine events to screens on the main actor.

[EngineBridge.swift](../Gather/EngineBridge.swift) starts a Python process off the main thread, writes requests to stdin and reads one JSON object per stdout line. Diagnostics go to stderr. [gui_bridge.py](../Gather/gui_bridge.py) handles inspection, start, resume, abandonment and independent verification. An unapproved job waits for `MERGE` or `cancel`. Stop interrupts the worker. Active operations use macOS caffeinate to discourage idle sleep.

```mermaid
flowchart TD
    A[Validate sources and destination] --> B[Hash and compare media]
    B --> C[Match sidecars and estimate space]
    C --> D{Approved?}
    D -->|Cancel| E[Retire preview]
    D -->|Build or approved resume| F[Check saved work and stage copies]
    F --> G[Apply eligible edits and write reports]
    G --> H[Verify outputs and recheck originals]
    H -->|Checks pass| I[Publish new folder]
```

[merge.py](../engine/merge.py) coordinates the pipeline. [local_inputs.py](../engine/local_inputs.py) validates local selections. [transfer.py](../engine/transfer.py) fingerprints archives and checks partial copies. [resume.py](../engine/resume.py) locks the checkout and validates checkpoint records. [progress.py](../engine/progress.py) supplies measured phase data and overall estimates to the terminal or GUI. Both launch paths share the journal and `continue_job`. The CLI remains usable without Swift.
