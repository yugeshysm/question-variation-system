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