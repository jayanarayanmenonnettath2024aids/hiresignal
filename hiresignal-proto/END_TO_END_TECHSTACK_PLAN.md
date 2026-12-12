# End-to-End Platform Tech Stack (Resume Ingestion to Onboarding)

For your prototype direction, the best approach is to keep Python plus React and evolve to a scalable, asynchronous architecture.

## Recommended Production Tech Stack

### 1. Frontend
- React with Next.js (candidate and recruiter web app plus admin dashboard)
- Tailwind CSS plus a component library (shadcn or MUI)
- Real-time batch progress via WebSockets or Server-Sent Events

### 2. API and Core Services
- Python FastAPI for API gateway and core business services
- gRPC for internal low-latency service-to-service communication
- OpenAPI contracts for external integrations (ATS, HRIS, payroll)

### 3. Async and Batch Processing (Critical Requirement)
- Message broker: Kafka (best for very high scale) or RabbitMQ (simpler to start)
- Workflow orchestration: Temporal (recommended) or Celery plus Redis for minimal migration effort
- Worker runtime: Python workers on Kubernetes
- Auto-scaling: Kubernetes plus KEDA based on queue lag and processing latency

### 4. Parsing and AI/NLP Layer
- Text extraction: Apache Tika with OCR fallback (Tesseract or Azure Document Intelligence)
- Resume parsing pipeline: spaCy plus transformer models
- Scoring and ranking: hybrid rules plus ML scoring service
- Embeddings and vector search: pgvector or OpenSearch/Elastic
- Model serving: FastAPI model microservice (optionally Ray Serve for higher scale)

### 5. Data Layer
- PostgreSQL for transactional data
- Redis for cache, rate limiting, and ephemeral job state
- Object storage: Azure Blob Storage or S3-compatible storage for resumes
- Analytics warehouse: ClickHouse, BigQuery, or Snowflake for BI and reporting

### 6. Onboarding and Business Workflow
- BPM/workflow engine: Temporal or Camunda for onboarding journeys
- E-signature integrations: DocuSign or Adobe Sign
- Notifications: SendGrid, Twilio, WhatsApp APIs
- Identity and access: Auth0, Azure AD B2C, or Keycloak
- Compliance and audit: immutable audit logs and encryption at rest/in transit

### 7. DevOps and Observability
- CI/CD: GitHub Actions
- Infrastructure as Code: Terraform
- Monitoring: Prometheus plus Grafana
- Centralized logging: ELK or OpenSearch stack
- Tracing: OpenTelemetry plus Jaeger/Tempo
- Secrets management: Azure Key Vault or HashiCorp Vault

## Performance Target: 500 Resumes in 5 Minutes, Fully Async

Required throughput:

- 500 / 300 = 1.67 resumes per second minimum

Worker sizing formula:

- workers needed = ceil((batch_size x avg_processing_seconds) / (time_window_seconds x utilization))

Example:

- batch_size = 500
- avg_processing_seconds = 4
- time_window_seconds = 300
- utilization = 0.7

Calculation:

- workers = ceil((500 x 4) / (300 x 0.7)) = 10

Recommendation:

- Keep a baseline of 10 workers
- Autoscale to 20 to 30 workers during spikes

## Hard Requirement: 10,000 Resumes Also in 5-6 Minutes

Target behavior:

- Every upload is split into fixed batches of 500 resumes.
- All batches are launched asynchronously in parallel.
- For 10,000 resumes, total batches = 10,000 / 500 = 20 parallel batches.
- Each batch has a strict SLO of 5 to 6 minutes.

What this means technically:

- Platform SLO is constant-time processing, not linear-time processing.
- To keep end-to-end time near 5 to 6 minutes for any volume, compute must scale horizontally with batch count.
- If compute or cloud quota cannot scale to required capacity, total time will increase. So constant time depends on reserved capacity and autoscaling limits.

Capacity model for constant-time SLO:

- Let workers_per_batch = ceil((500 x avg_processing_seconds) / (360 x utilization))
- Total workers needed = workers_per_batch x number_of_parallel_batches

Example for 10,000 resumes:

- number_of_parallel_batches = 20
- If avg_processing_seconds = 4 and utilization = 0.7:
- workers_per_batch = ceil((500 x 4) / (360 x 0.7)) = 8
- total_workers_needed = 8 x 20 = 160 active workers

Implementation rules to enforce:

1. Batch splitter always emits chunks of 500.
2. One orchestration workflow per batch (Temporal recommended).
3. One queue partition or routing key per batch for parallel isolation.
4. KEDA scales workers from queue lag to at least total_workers_needed.
5. Pre-warm baseline nodes and use cluster autoscaler with headroom.
6. Enforce max queue wait time less than 30 seconds, otherwise trigger emergency scale-up.
7. Keep idempotency keys to avoid duplicate work during retries.
8. Use dead-letter queues and per-batch retry budgets.
9. Track SLO metrics: p95 batch duration, queue wait, parse latency, score latency.
10. Add admission control when incoming load exceeds provisioned quota.

Cloud and infra prerequisites:

- Sufficient Kubernetes node quota and CPU/memory limits for peak parallel workers.
- Broker throughput sized for burst fan-out (Kafka partitions or RabbitMQ queues/channels).
- Postgres connection pooling (PgBouncer) and Redis sized for high concurrency.
- Object storage read throughput validated for concurrent file access.

Non-negotiable note:

- The 5 to 6 minute completion target for any resume count is achievable only with elastic capacity that scales proportionally to input size.
- Without that capacity reservation and autoscaling envelope, time will not remain constant.

## Async Batch Architecture You Should Implement

1. Batch API receives upload, creates Batch ID, returns immediately with Accepted.
2. Resume files are stored in object storage.
3. Each resume becomes an independent queue message.
4. Parallel workers process resumes with idempotency keys.
5. Failed jobs go to retry queue, then dead-letter queue if exhausted.
6. Batch status is aggregated from child jobs and streamed to UI in real time.
7. Autoscaling is driven by queue lag plus processing latency.
8. API remains non-blocking; all heavy parsing and scoring is asynchronous.

## Practical Migration Path from Current Prototype

1. Keep FastAPI plus React as the base.
2. Introduce Kafka (or RabbitMQ) and Temporal.
3. Move parsing and scoring into dedicated worker services.
4. Add Redis caching and Postgres job-state tables.
5. Deploy workers and services on Kubernetes with KEDA autoscaling.
6. Add OpenTelemetry and SLA dashboards for throughput and failure visibility.

## Optional Next Deliverables

1. Service-by-service architecture diagram.
2. Phased execution roadmap (MVP to Scale to Enterprise).
3. Capacity sizing model tuned to your real parser latency benchmarks.
