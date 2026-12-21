# VOID WALKER — AI Assessment Generation & Reliability System

> **HackWithAMYPO 2026 | PS8 + PS2**

An AI-powered assessment system that combines **question variation generation** with **AI-generated content reliability analysis**.

The system is designed around a simple principle:

**Generate → Validate → Verify → Review**

Instead of treating an LLM's output as automatically trustworthy, the system generates diverse assessment content, validates the generated questions, and analyzes AI-generated content for reliability before instructor use.

---

## 🎯 Problem

Creating multiple versions of an assessment question manually is time-consuming.

Simply changing a few words does not create a meaningful variation. A useful variation should preserve:

- Learning objective
- Topic and key concepts
- Difficulty
- Cognitive operation
- Correctness

At the same time, AI-generated content can contain:

- Hallucinated facts
- Unsupported claims
- Contradictory statements
- Semantically incorrect information

Therefore, our solution combines **generation and reliability analysis** into one assessment workflow.

---

# 💡 Solution

VOID WALKER combines two problem statements:

### PS8 — Assignment Question Iteration & Variation Generation System

Generates meaningful variations of a seed question while attempting to preserve its learning objective, difficulty, and key concepts.

### PS2 — AI Hallucination Detection & Reliability Scoring System

Analyzes AI-generated content and produces:

- Reliability score
- Hallucination probability
- Factual consistency
- Semantic correctness
- Verdict
- Explainable flagged spans
- Contradictions
- Unsupported claims

---

# 🔄 System Workflow

```text
                    INSTRUCTOR
                        │
                        ▼
                 SEED QUESTION
                        │
                        ▼
               ┌─────────────────┐
               │  PS8 GENERATOR  │
               └────────┬────────┘
                        │
                        ▼
             QUESTION VARIATIONS
                        │
                        ▼
              VALIDATION LAYER
                        │
                        ▼
           GENERATED QUESTION CONTENT
                        │
                        ▼
               ┌─────────────────┐
               │ PS2 VERIFICATION│
               └────────┬────────┘
                        │
          ┌─────────────┼─────────────┐
          ▼             ▼             ▼
      RELIABLE      UNCERTAIN      PROBLEMATIC
          │             │             │
          ▼             ▼             ▼
       ACCEPT         REVIEW       REGENERATE
                        │
                        ▼
                 INSTRUCTOR REVIEW
```

---

## Local configuration

The application reads configuration from environment variables or a root-level
`.env` file. Start from the placeholder file and edit the local copy privately:

```cmd
copy .env.example .env
notepad .env
```

Set `DATABASE_URL` to the PostgreSQL instance already in use. The example uses
the `POSTGRES_*` values below it; use a URL-safe local password or percent-encode
reserved characters in the URL. Do not commit `.env`. The application requires
`DATABASE_URL` and validates its PostgreSQL driver, host, and database at startup.

Supported settings are `DATABASE_URL`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL`,
`OLLAMA_TIMEOUT`, `OLLAMA_KEEP_ALIVE`, `APP_ENV`, and `LOG_LEVEL`. The default
model is `qwen2.5:7b`; the default inference timeout is 600 seconds for local
CPU inference.

Install the pinned dependencies and run the existing API from Windows CMD:

```cmd
.venv\Scripts\activate
python -m pip install -r requirements.txt
python -m uvicorn backend.app.main:app --reload
```

For the optional container deployment, use
`docker/docker-compose.deploy.yml`. It defines a separate PostgreSQL volume and
binds its database port to 5433 to avoid colliding with the existing local
PostgreSQL service. Set `OLLAMA_BASE_URL` to a host-reachable Ollama URL (for
example, `http://host.docker.internal:11434`) when running the API in Docker.
The deployment configuration is provided but has not been built or started.

## Phase 2.4 — generated answer keys

The generator drafts questions and answer keys in groups of up to five.
For multi-question requests it may include one spare candidate within this
limit to absorb rejections. Only accepted items up to the requested count
are saved. Draft, review and verification calls use Ollama JSON schemas.
Verification retries a malformed report once and retains strict validation. The API
accepts optional `reference_text` (up to 2,000 characters) alongside `question`
and `num_variations`. It sends the excerpt to the configured Ollama server for
drafting and review. The excerpt is not saved separately, but generated content
may include information from it.

The application derives the operation, objective and difficulty from the seed.
It screens candidates for missing answers, repeated questions, duplicates,
and supported arithmetic patterns. A second call to the same model reviews the
survivors against the original task and any supplied excerpt. Failed or malformed
reviews do not count as accepted answers. Retries are bounded. The API retries only the missing items. If the full count cannot pass review,
it returns HTTP 502 without saving any questions or the seed. Review adds latency and is not independent fact checking.

Example `POST /generate` response (shortened):

```json
{
  "seed_question": "Explain how CPU cache improves processor performance.",
  "question_id": 27,
  "requested_variations": 1,
  "analysis": {
    "topic": "Computer Architecture",
    "question_type": "Explanation",
    "difficulty": "Medium",
    "key_concepts": ["cpu", "cache"]
  },
  "variations": [
    {
      "variation_id": 1,
      "question": "Explain how a cache helps a CPU process telemetry data.",
      "answer_key": "A CPU cache stores recently or frequently used data near the processor, reducing average memory-access latency.",
      "changed_aspect": "Telemetry processing context",
      "learning_objective": "Explanation: Explain how CPU cache improves processor performance.",
      "cognitive_operation": "Explanation",
      "difficulty": "Medium",
      "similarity_score": 0.31
    }
  ],
  "accepted_variation_count": 1,
  "saved_variations": 1,
  "status": "generated_and_saved"
}
```

### Database migration

The application does not run schema migrations automatically. Apply this
additive, idempotent PostgreSQL migration manually to the target database:

```cmd
psql -h <host> -U <user> -d <database> -v ON_ERROR_STOP=1 -f database/migrations/2026_12_20_add_variation_answer_key.sql
```

The migration adds nullable `variations.answer_key TEXT`; existing rows remain
valid with `NULL` answer keys. Do not run it against a different environment
than intended.

### Limitations

Review answer keys against course materials before use. The arithmetic checks
cover specific forms of rectangle area, perimeter and translational kinetic
energy in SI units. They do not validate arbitrary equations or factual claims.

## Cancelling inference

Send a fresh random UUID in the `X-Job-ID` header on `POST /generate` or
`POST /api/v1/verify`. Keep this value private. To stop that request, send
`POST /api/v1/cancel` with the same header. No body is needed. A successful
cancel response acknowledges the signal. The original request returns HTTP
409 with `Request cancelled.` after cancellation. The API closes its active
Ollama connection and rolls back pending database changes before releasing
the inference slot. Cancellation cannot undo a committed result.

Workers sharing the same PostgreSQL database can cancel each other's jobs.
The existing single inference slot remains shared. Its owner registers the
random job ID and database session PID in `inference_control`. The first
registration creates this table if absent, so provision the table using
`CREATE` from `backend/app/job_store.py` if the application role lacks creation
rights. No prompts or answers are stored there. The owner polls roughly every
200 ms during model calls. Removing the row before commit and marking it
cancelled use the same database row lock. Once sealed, cancellation returns
409 locally or 404 remotely. An unknown ID returns 404. A crashed owner's
registration is replaced by the next job. Direct disconnects are also checked,
but proxies may hide them, so the browser explicitly requests cancellation.

For multiple workers use `python -m uvicorn backend.app.main:app --workers 2`
without the development reload flag. Deploy matching versions on all workers.

## Frontend dashboard

The React/Vite dashboard is in `frontend/`. It uses the Vite development proxy
to forward `/generate` and `/api` requests to `http://127.0.0.1:8000`; the
FastAPI backend must be running separately.

```cmd
cd frontend
npm install
npm run dev
```

Open the local URL printed by Vite. To create a production build, run
`npm run build` from `frontend/`.

## Deployment security

The API does not authenticate or authorize callers. Compose binds ports to localhost, but this is not access control: local processes can still call the API.
Add authentication, authorization and rate limiting before exposing it to a network.

The inference guard combines a process-local semaphore with a PostgreSQL session advisory lock shared by workers using the same database. A busy gate returns 429; unavailable coordination returns 503. Losing the lock session during inference can release the lock early, so this is not a strict fencing guarantee. Separate databases do not coordinate.
