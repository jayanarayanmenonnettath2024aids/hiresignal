# Resume to Onboarding Platform Workflow

## Purpose
This document explains the complete workflow for a production platform that starts with resume ingestion and ends with candidate onboarding. It also explains the core logic used for parsing, scoring, ranking, and batch execution.

## Business Outcome
- Faster hiring cycle from sourcing to onboarding
- Standard and fair candidate evaluation
- High volume processing with predictable turnaround time
- Clear audit trail for decisions and compliance

## Current Prototype Workflow

This is what the current prototype already does.

1. Recruiter creates a job and uploads resumes.
2. Backend stores resume files and job data.
3. Resume parser extracts text and key fields.
4. Scoring service compares each resume against the job.
5. Results are shown in the frontend as ranked candidates.
6. Recruiter can review the ranked list and basic analytics.

Current scope limits in prototype stage:
- Onboarding workflow is not fully automated yet.
- Enterprise scale controls are partial.
- Full compliance and governance features are in planned phases.

## End to End Workflow

### 1. Job Setup
- Recruiter creates a job with title, location, experience range, required skills, optional skills, and priority tags.
- The system stores a normalized job profile.
- The profile is converted into search and scoring features.

### 2. Resume Ingestion
- Resumes are uploaded by recruiters, career pages, referrals, or ATS connectors.
- Files are stored in object storage.
- Metadata is recorded: source, timestamp, tenant, and file checksum.
- Duplicate resumes are detected using checksum and candidate identity keys.

### 3. Batch Split and Async Execution
- Incoming resumes are grouped into fixed batches of 500.
- Each batch is submitted as an independent async workflow.
- All batches run in parallel.
- Each resume in a batch is processed as an independent task.

### 4. Parsing Pipeline
- Document text is extracted from PDF, DOCX, and image based files.
- OCR is applied when text is not directly readable.
- Content is cleaned and normalized.
- Structured fields are extracted:
  - Name and contact details
  - Education history
  - Work experience timeline
  - Skills and certifications
  - Projects and achievements

### 5. Feature Engineering
- Extracted resume data is converted into machine readable features.
- Job description is converted into the same feature space.
- Features include:
  - Skill overlap
  - Experience relevance
  - Domain match
  - Recency and continuity
  - Education and certification fit

### 6. Scoring and Ranking
- Every candidate receives a composite score.
- Scores are calculated with weighted components.
- Candidates are ranked per job.
- Explainability data is stored for each score.

### 7. Recruiter Review and Shortlisting
- Recruiter sees ranked candidates with score breakdown.
- Filters are available for skills, location, experience, and source.
- Recruiter marks candidates as shortlisted, rejected, or hold.
- Feedback updates ranking quality over time.

### 8. Interview and Selection Workflow
- Shortlisted candidates move into interview stages.
- Scheduling, panel assignments, and status updates are tracked.
- Interview feedback is consolidated into a final decision score.

### 9. Offer and Onboarding
- Offer packets are generated from approved templates.
- E-signature and document collection are integrated.
- Onboarding tasks are triggered automatically:
  - Identity verification
  - Policy acknowledgments
  - Joining checklist
  - HR system handoff

### 10. Analytics and Governance
- Dashboards track funnel conversion, processing SLA, and source quality.
- Audit logs capture each system and user action.
- Data retention, masking, and access controls support compliance.

## Core Algorithms and Logic

### A. Batch Orchestration Logic
Objective: keep each batch of 500 resumes within 5 to 6 minutes.

1. Split input resumes into chunks of 500.
2. Create one workflow per chunk.
3. Publish one message per resume.
4. Workers consume messages in parallel.
5. Retry transient failures with exponential backoff.
6. Move permanent failures to dead letter queue.
7. Mark batch complete when all resume tasks are closed.

Pseudo logic:

```text
batches = split(resumes, size=500)
for each batch in batches:
    start_async_workflow(batch)

worker_loop:
    task = fetch_next_resume_task()
    result = process_resume(task)
    if result == transient_failure:
        retry_with_backoff(task)
    elif result == permanent_failure:
        send_to_dead_letter(task)
    else:
        mark_success(task)
```

### B. Throughput Sizing Logic
Let:
- B = batch size (500)
- T = target seconds per batch (300 to 360)
- P = average processing seconds per resume
- U = worker utilization factor (0.65 to 0.75)

Workers per batch:

```text
workers_per_batch = ceil((B * P) / (T * U))
```

Total workers:

```text
total_workers = workers_per_batch * number_of_parallel_batches
```

Example for 10,000 resumes:
- Number of batches = 20
- If P = 4 and U = 0.7, workers per batch is about 8
- Total workers needed is about 160

### C. Candidate Scoring Logic
Composite score uses weighted components with configurable business weights.

```text
score =
  w1 * skill_match +
  w2 * experience_match +
  w3 * education_match +
  w4 * domain_relevance +
  w5 * recency_factor +
  w6 * stability_factor
```

Rules:
- Required skill miss can apply a hard penalty.
- Nice to have skills add bonus points.
- Recent relevant experience gets higher weight.
- Large unexplained gaps reduce continuity score.

### D. Duplicate and Idempotency Logic
- File checksum prevents repeated file processing.
- Candidate identity key prevents duplicate profiles.
- Task idempotency key prevents duplicate async execution.
- Safe retries do not create duplicate records.

### E. Quality and Drift Logic
- Parsing accuracy is sampled and reviewed.
- Score distribution is monitored by job family.
- Ranking quality is validated against hiring outcomes.
- Model and rule updates are versioned with rollback support.

## Suggested Technology Stack

### Application Layer
- Frontend: React with Next.js
- API: Python FastAPI
- Internal calls: gRPC for performance sensitive paths

### Async and Processing Layer
- Broker: Kafka or RabbitMQ
- Workflow: Temporal
- Workers: Python worker services on Kubernetes
- Autoscaling: KEDA based on queue lag and latency

### Data and Storage Layer
- Transactional DB: PostgreSQL
- Cache and transient state: Redis
- Resume storage: Azure Blob Storage or S3 compatible storage
- Analytics: ClickHouse, BigQuery, or Snowflake

### Operations Layer
- CI/CD: GitHub Actions
- IaC: Terraform
- Observability: Prometheus, Grafana, OpenTelemetry
- Logs: OpenSearch or ELK
- Secrets: Key Vault or Vault

## Reliability and SLA Controls
- Queue lag threshold alerts
- Batch timeout and escalation policy
- Backpressure and admission control
- Multi AZ deployment for critical services
- Disaster recovery runbook with tested restore steps

## Security and Compliance Controls
- Tenant level data isolation
- Encryption at rest and in transit
- Role based access control
- PII masking in logs and analytics
- Full audit history for candidate lifecycle events

## Implementation Phases

### Phase 1: Foundation
- Core ingestion, parsing, scoring, and recruiter dashboard
- Async pipeline for 500 resume batch target

### Phase 2: Scale
- Parallel multi batch orchestration
- Autoscaling and throughput tuning for high volume
- Advanced dashboards and SLA controls

### Phase 3: Enterprise
- Full onboarding workflow integrations
- Compliance hardening and governance automation
- Continuous ranking optimization from feedback loops

## Success Metrics
- Batch completion time for 500 resumes
- End to end completion time for 10,000 resumes
- Parsing accuracy and field completeness
- Shortlist precision and recruiter acceptance rate
- Offer to onboarding conversion rate
- Platform uptime and error budget compliance
