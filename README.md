# RAG Agent with TiDB Cloud and DeepSeek (Ollama)

This project is a minimal Retrieval-Augmented Generation (RAG) agent that stores document chunks and 1024‑dim embeddings in TiDB Cloud (`VECTOR(1024)`), retrieves the most relevant chunks via cosine similarity, and prompts a local LLM (DeepSeek via Ollama) to answer user questions grounded in your data. It includes scripts to initialize the schema, ingest a CSV knowledge base, and run a chat query end‑to‑end.

## Architecture

```mermaid
graph TD
  U["User (Browser)"] --> F["React Frontend (Vite)"]
  F -->|POST /chat| A["FastAPI (scripts/api.py)"]
  A -->|ensure_session / add_message| M1["TiDB: chat_sessions & chat_messages"]
  A -->|embed_text| E["Sentence-Transformers (BAAI/bge-m3)"]
  A -->|search_top_k| D["TiDB: documents (VECTOR(1024))"]
  A -->|prompt| L["Ollama (DeepSeek)"]
  A -->|/metrics| P["Prometheus Scraper"]
  A -->|errors| S["Sentry"]
  A --> F
```

## Prerequisites

- Python 3.9+
- TiDB Cloud Serverless
- Ollama running locally with a DeepSeek model (`deepseek-llm:latest`)

## Setup

1. Copy env

```bash
cp .env.example .env
# Fill TIDB_HOST, TIDB_USER, TIDB_PASSWORD, TIDB_DATABASE
```

2. Install dependencies

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .[full]
```

3. Initialize schema

```bash
python scripts/init_db.py
```

## Ingest CSV

CSV must include a `text` column. Optional `id` or `source` columns.

```bash
python scripts/ingest_csv.py data/knowledge.csv --text_col text --id_col id --source_col source
```

## Run the model (first-time warm-up)

Ensure the model is downloaded and responsive, then Ctrl+C to exit:

```bash
ollama run deepseek-llm:latest
```

## Ask a question (CLI)

```bash
python scripts/chat.py "Apa itu TiDB Cloud?"
```

## Run API server (FastAPI)

```bash
uvicorn scripts.api:app --host 0.0.0.0 --port 8000 --reload
```

Environment:

- `ALLOWED_ORIGINS`: comma-separated origins for CORS. Default: `http://localhost:5173,http://127.0.0.1:5173`.
- `SENTRY_DSN`: optional; enable error reporting if set.

Endpoints:

- `GET /health` → `{ "status": "ok" }`
- `GET /metrics` → Prometheus exposition format
- `POST /chat` → body `{ "query": string, "k"?: number, "session_id"?: string }` returns `{ answer, sources }`

Example:

```bash
curl -X POST http://localhost:8000/chat \
  -H 'Content-Type: application/json' \
  -d '{"query":"Apa itu TiDB Cloud?","k":5,"session_id":"abc123"}'
```

## Run Frontend (Vite + React)

```bash
cd frontend
npm install
npm run dev
```

- API base defaults to `http://localhost:8000`. Override via `frontend/.env`:

```env
VITE_API_BASE=http://localhost:8000
```

- The UI persists a `session_id` in `localStorage` to enable multi-turn memory using TiDB tables `chat_sessions` and `chat_messages`.

## Docker

Build and run with Compose:

```bash
docker compose up --build
```

Images/targets:

- API: multi-stage `Dockerfile` target `api` (exposes 8000)
- Frontend: `frontend` (Nginx serving built assets on 5173 via compose)

Compose uses environment variables for TiDB connection and optional `SENTRY_DSN`.

## Notes

- Embeddings use `BAAI/bge-m3` with 1024 dims; TiDB column is `VECTOR(1024)`.
- Retrieval orders by cosine distance using `VEC_COSINE_DISTANCE`.
- If your TiDB version supports vector indexes, uncomment the index DDL in `rag_agent/schema.py`.

## Codex Cloud and offline quality checks

Follow the [Codex Cloud guide](https://learn.chatgpt.com/docs/environments/cloud-environments).
Choose Work in > Cloud > Select environment > Create environment. Select this
repository and choose Get started. Review the setup report and files, save
changes and select Publish. Start a new task on the feature branch.
Automatic environment setup was not verified. If a fresh task lacks .venv
or test dependencies, run this fallback from the repository root with Python
3.12 and system CA certificates. It reuses installed packages and only needs
package downloads for missing dependencies.

```sh
sh scripts/bootstrap.sh
```

Allow PyPI and files.pythonhosted.org over HTTPS for installation. Leave agent
internet off and use a clean checkout without .env or SENTRY_DSN for offline tests.

```sh
.venv/bin/python -m unittest discover -s tests
.venv/bin/python -m scripts.evaluate
```

The five synthetic Indonesian cases exercise POST /chat with mocked storage,
generation and binary token cosine ranking (source name breaks ties).
Four answerable cases average distinct expected sources retrieved / expected
sources and correct returned source IDs / returned IDs (zero if missing).
Correct IDs must be expected and retrieved. One unanswerable case checks refusal,
empty sources and zero generation calls. These are source checks only. They
cannot measure claim support, BGE-M3 quality or TiDB performance.

API and CLI skip Ollama on empty, blank or invalid-distance results. The API
keeps its answer/sources shape and saves the refusal. Optional RAG_MAX_DISTANCE
is an inclusive cosine cutoff in [0,2], default 2. The fixture uses 0.99 to
exclude zero overlap. Calibrate separately on labeled examples before enabling
a tighter cutoff. By default unrelated finite matches can still reach Ollama.

### Optional direct sandbox check

Use only a reviewed checkout and a dedicated empty sandbox with a restricted
login, no write privileges and network access limited to your runner. No schema
initialization is needed. Set nonsecret variables TIDB_SANDBOX=1, TIDB_HOST
(certificate DNS name), TIDB_PORT (usually 4000), TIDB_DATABASE and optionally
TIDB_SSL_CA (trusted PEM bundle path, defaults to system CA file). On a trusted
local or CI runner, inject TIDB_USER and TIDB_PASSWORD from a secret manager.
Run without shell tracing

```sh
.venv/bin/python -m scripts.tidb_smoke
```

The flag is operator confirmation, not proof of sandbox isolation. The check
ignores .env and runs only SELECT 1. All application connections now require
verified TLS and hostname validation even if TIDB_SSL_MODE requests weaker
settings. Plaintext local databases need TLS configuration.

Cloud TCP requires an allowed destination and HTTP CONNECT via `proxy:8088`.
Preserve the cluster hostname for proxy DNS and TLS verification. This MySQL
client does not configure the tunnel. Use a trusted local or CI runner unless
a compatible forwarding setup has been verified for the sandbox host and port.
Only then use Personal vault environment variables scoped to this environment
for disposable, least-privilege sandbox credentials. Tasks can read raw variable
values. TCP tunnels cannot substitute network secrets.

If available, [TiDB Cloud Data Service](https://docs.pingcap.com/tidbcloud/data-service-overview/)
can expose a separate authenticated, fixed SELECT 1 endpoint. Restrict a Network
secret (HTTP secret) to that endpoint's hostname. During setup and tasks the
HTTPS proxy substitutes the placeholder only for matching requests on port 443.
This needs a separate HTTP client and would not verify the application's MySQL path.

For the full app install `pip install -e '.[full]'` in the activated environment.
Plan for model downloads or pre-cache BGE-M3 and run Ollama on a reachable
trusted host. Cloud localhost refers to the Cloud machine. The chat service
writes session history, so keep its database separate from the probe login.
