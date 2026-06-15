# Jade

A local-first personal chatbot that runs entirely on your machine. No API keys, no subscriptions, no data leaving your computer.

Jade uses [Ollama](https://ollama.com) to run open-source LLMs locally and builds a **persistent knowledge layer** from your conversations over time. The more you talk to Jade, the more it remembers about you — your preferences, facts you've shared, and instructions you've given.

## How it works

```
User message
    │
    ▼
┌─────────────────────┐
│  Retrieve memories   │ ◄── SQLite FTS5 search against stored knowledge
│  relevant to input   │
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  Build prompt with   │ ◄── System prompt + memory context + conversation history
│  memory context      │
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  Generate response   │ ◄── Ollama (qwen2.5:7b) via streaming SSE
│  via local LLM       │
└─────────┬───────────┘
          │
          ▼
┌─────────────────────┐
│  Extract new         │ ◄── Background task using smaller model (qwen2.5:1.5b)
│  memories from chat  │     pulls out facts, preferences, and instructions
└─────────────────────┘
```

Every conversation and message is persisted in a local SQLite database. After each response, a background extraction step identifies anything worth remembering — your name, where you work, tools you prefer, instructions you've given — and stores it for future recall.

## Prerequisites

- **Python 3.12+**
- **[uv](https://docs.astral.sh/uv/)** — Python package and project manager
- **[Ollama](https://ollama.com)** — local LLM runtime

### Install Ollama

Download and install from [ollama.com](https://ollama.com), then pull the required models:

```bash
# Primary chat model (~4.4 GB)
ollama pull qwen2.5:7b

# Lightweight model for memory extraction (~1.0 GB)
ollama pull qwen2.5:1.5b
```

You can substitute other models by setting environment variables (see [Configuration](#configuration)).

### Install uv

If you don't have uv installed:

```bash
# macOS / Linux
curl -LsSf https://astral.sh/uv/install.sh | sh

# Windows
pip install uv
```

## Quickstart

```bash
# Clone and enter the project
cd jade

# Copy the example environment file
cp .env.example .env

# Install dependencies
uv sync

# Pull the required models (one-time download)
ollama pull qwen2.5:7b
ollama pull qwen2.5:1.5b

# Make sure Ollama is running
ollama serve

# Start Jade
uv run uvicorn jade.main:app --reload
```

Jade starts at `http://localhost:8000`. API docs are available at `http://localhost:8000/docs`.

## API reference

### `POST /chat`

Send a message and get a response.

**Query parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `stream` | bool | `true` | `true` for SSE streaming, `false` for full JSON response |

**Request body:**
```json
{
  "message": "My name is Josh and I work at UST",
  "conversation_id": null
}
```

- `message` (required) — your message text
- `conversation_id` (optional) — resume an existing conversation; omit to start a new one

**Response (non-streaming, `?stream=false`):**
```json
{
  "conversation_id": "a1b2c3d4...",
  "response": "Nice to meet you, Josh! What are you working on at UST?"
}
```

**Response (streaming, default):**

Server-Sent Events stream. Each event is a JSON object:

```
data: {"chunk": "Nice to "}
data: {"chunk": "meet you, "}
data: {"chunk": "Josh!"}
data: {"done": true, "conversation_id": "a1b2c3d4..."}
```

### `GET /conversations`

List recent conversations, newest first.

**Query parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `limit` | int | `50` | Max conversations to return |

**Response:**
```json
[
  {
    "id": "a1b2c3d4...",
    "title": "My name is Josh and I work at UST",
    "created_at": "2025-06-15T12:00:00Z",
    "updated_at": "2025-06-15T12:05:00Z"
  }
]
```

### `GET /conversations/{conversation_id}`

Get a full conversation with all messages.

**Response:**
```json
{
  "id": "a1b2c3d4...",
  "title": "My name is Josh and I work at UST",
  "created_at": "2025-06-15T12:00:00Z",
  "updated_at": "2025-06-15T12:05:00Z",
  "messages": [
    {
      "id": "e5f6g7h8...",
      "role": "user",
      "content": "My name is Josh and I work at UST",
      "created_at": "2025-06-15T12:00:00Z"
    },
    {
      "id": "i9j0k1l2...",
      "role": "assistant",
      "content": "Nice to meet you, Josh! What are you working on at UST?",
      "created_at": "2025-06-15T12:00:02Z"
    }
  ]
}
```

### `GET /memories`

List all stored memories.

**Query parameters:**
| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `category` | string | `null` | Filter by category: `fact`, `preference`, or `instruction` |
| `limit` | int | `100` | Max memories to return |

**Response:**
```json
[
  {
    "id": "m1n2o3p4...",
    "source_conversation_id": "a1b2c3d4...",
    "content": "User's name is Josh",
    "category": "fact",
    "created_at": "2025-06-15T12:00:05Z"
  },
  {
    "id": "q5r6s7t8...",
    "source_conversation_id": "a1b2c3d4...",
    "content": "User works at UST",
    "category": "fact",
    "created_at": "2025-06-15T12:00:05Z"
  }
]
```

### `DELETE /memories/{memory_id}`

Delete a specific memory (make Jade forget something).

**Response:**
```json
{
  "deleted": "m1n2o3p4..."
}
```

### `GET /health`

Check system status.

**Response:**
```json
{
  "status": "ok",
  "ollama": "connected",
  "model": "qwen2.5:7b",
  "database": "ok"
}
```

## Configuration

All settings are read from environment variables or a `.env` file in the project root.

| Variable | Default | Description |
|----------|---------|-------------|
| `JADE_MODEL` | `qwen2.5:7b` | Ollama model for chat responses |
| `EXTRACTION_MODEL` | `qwen2.5:1.5b` | Ollama model for memory extraction (smaller = faster) |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama API endpoint |

### Choosing different models

Any model available through Ollama works. Some options:

| Model | Size | Notes |
|-------|------|-------|
| `qwen2.5:7b` | ~4.4 GB | Default. Good balance of quality and speed |
| `qwen2.5:14b` | ~8.9 GB | Better quality, needs more RAM |
| `llama3.2:3b` | ~2.0 GB | Faster, lower quality. Good for testing |
| `gemma2:9b` | ~5.4 GB | Strong alternative to Qwen |
| `mistral:7b` | ~4.1 GB | Good general-purpose option |

## Project structure

```
jade/
  src/jade/
    main.py              # FastAPI app, lifespan hooks, /health endpoint
    config.py            # Settings from environment variables
    db.py                # SQLite engine, FTS5 virtual table setup
    models/
      database.py        # SQLModel table definitions (Conversation, Message, Memory)
      schemas.py         # Pydantic request/response schemas
    routes/
      chat.py            # POST /chat — streaming + JSON response modes
      conversations.py   # GET /conversations, GET /conversations/{id}
      memories.py        # GET /memories, DELETE /memories/{id}
    services/
      ollama.py          # Async HTTP client for Ollama
      memory.py          # Memory extraction, FTS5 retrieval, context building
  .env.example           # Template for environment variables
  pyproject.toml         # Project metadata and dependencies
```

## Usage examples

### Start a conversation

```bash
curl -s -X POST http://localhost:8000/chat?stream=false \
  -H "Content-Type: application/json" \
  -d '{"message": "Hi, my name is Josh. I prefer TypeScript over JavaScript and I use pnpm."}' | python -m json.tool
```

### Continue the conversation

```bash
curl -s -X POST http://localhost:8000/chat?stream=false \
  -H "Content-Type: application/json" \
  -d '{"message": "What package manager do I use?", "conversation_id": "CONVERSATION_ID_FROM_ABOVE"}' | python -m json.tool
```

### Check what Jade remembers

```bash
curl -s http://localhost:8000/memories | python -m json.tool
```

### Make Jade forget something

```bash
curl -s -X DELETE http://localhost:8000/memories/MEMORY_ID
```

### Stream a response (default)

```bash
curl -N -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{"message": "Tell me a short story"}'
```

## Data storage

All data lives in a single `jade.db` SQLite file in the project root. The database uses WAL mode for better concurrent read performance and FTS5 for full-text search over memories.

To start fresh, stop the server and delete the database:

```bash
rm jade.db
```

## Troubleshooting

**"Cannot reach Ollama"** — Make sure Ollama is running. Start it with `ollama serve` in a separate terminal.

**"Model not found"** — Pull the model first: `ollama pull qwen2.5:7b`

**Memory extraction produces no results** — The extraction model may not be pulled. Run `ollama pull qwen2.5:1.5b`. Check the server logs for extraction warnings.

**Slow responses** — Model inference speed depends on your hardware. If responses are too slow, try a smaller model like `llama3.2:3b` by setting `JADE_MODEL=llama3.2:3b` in your `.env` file.

## Roadmap

Future improvements worth considering:

- **Vector search** — Replace FTS5 with embedding-based similarity search (via `chromadb` or `pgvector`) for better memory retrieval
- **Memory summarization** — Periodically consolidate related memories to prevent bloat
- **Web UI** — A simple chat frontend
- **Multi-user support** — Separate memory stores per user
- **RAG over documents** — Let Jade ingest and reference local files
