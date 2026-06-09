# APS Frontend (P3)

React + Vite + TS (ADR-0007). Build the three screens in docs/WIREFRAMES.md against
docs/API_CONTRACT.md. Develop on the mock first:

```bash
# terminal 1 (repo root): uvicorn aps.api.mock:app --reload
# terminal 2:
npm install && npm run dev
```

Structure:
  src/api.ts          # typed client mirroring API_CONTRACT shapes
  src/useRunEvents.ts # EventSource hook: events -> state
  src/RunConsole.tsx  # screen 1
  src/PipelineView.tsx# screen 2 (AgentRail, ToolStream, EvidenceList)
  src/ArtifactViewer.tsx # screen 3
