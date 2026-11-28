# Architecture

```mermaid
flowchart LR
  A[Blob input/] -->|BlobCreated| B[Event Grid]
  B --> C[Function dispatcher]
  C -->|valide| D[(File inference-requests)]
  C -->|invalide| R[Blob rejected/]
  D --> E[Function worker]
  D -.->|5 échecs| P[(File poison)]
  E -->|POST /predict| F[API ML - Container Apps 0 à 2 réplicas]
  E --> G[Blob output/]
  E --> H[(Cosmos DB)]
  H --> I[Function recent /api/recent]
  I --> J[Tableau de bord $web]
```

Transverse : Application Insights (OpenTelemetry), GitHub Actions (CI/CD, OIDC), identités managées,
budget et alertes.
