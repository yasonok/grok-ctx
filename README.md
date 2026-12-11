# grok-ctx

[![CI](https://github.com/yasonok/grok-ctx/actions/workflows/ci.yml/badge.svg)](https://github.com/yasonok/grok-ctx/actions/workflows/ci.yml)

```bash
pip install -r requirements.txt
```

A small local service that turns a pile of notes and document chunks into one
short, sourced context block, then hands that block to a chat model so the
answer stays inside what the local corpus actually says.

It ships with a fictional demo corpus, so it runs offline out of the box.

Traditional Chinese version: [README.zh-TW.md](README.zh-TW.md).

## Why

Feeding a whole knowledge base to a model wastes tokens and invites the model
to fill gaps with guesses. `grok-ctx` does the boring part first:

- a keyword retriever over local notes and documents (no vector database, no
  embedding model, no cloud service);
- a budgeted context block with a hard character limit, document chunks first
  and a capped share for the notes;
- every line carries a reference, and a second endpoint returns the full text
  behind a reference;
- an answer endpoint that refuses to guess: when the corpus has nothing, it
  says so.

The pattern is generic. Point it at your own notes and documents and it keeps
the same behaviour.

## Features

- `GET /health` - liveness plus the list of endpoints.
- `GET /ctx?query=...&budget=600` - merged context block, also accepts `POST`
  with `{"query": "...", "budget": 600}`.
- `GET /expand?ref=rag:doc#0` - full text behind a reference, also accepts
  `POST`.
- `GET /search?query=...&k=5` - raw hits with `text`, `title`, `url` and
  `score`, optional `filters`, also accepts `POST`.
- `POST /ask` - build the context, call the model, return the answer together
  with the sources it was built from.
- A command line with the same operations.

## Install

```bash
python -m venv .venv
. .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

The runtime itself uses only the Python standard library (Python 3.9 or newer;
CI runs 3.9, 3.11 and 3.13). `requirements.txt`
lists `pytest` and `ruff`, which are only needed for the tests and the lint
step.

## Run

```bash
python -m grok_ctx.server --port 8080
```

The service binds to `127.0.0.1` only and refuses any other address.

```bash
curl "http://127.0.0.1:8080/health"
curl "http://127.0.0.1:8080/ctx?query=HL-01&budget=600"
curl -X POST http://127.0.0.1:8080/ask \
  -H "Content-Type: application/json" \
  -d '{"query":"HL-01 filter replacement"}'
```

## Command line

```bash
python -m grok_ctx.cli "HL-01 filter replacement"
python -m grok_ctx.cli "HL-01 filter replacement" --budget 400 --json
python -m grok_ctx.cli --expand rag:product:HL-01#1
python -m grok_ctx.cli --search "delivery" --json
python -m grok_ctx.cli --ask "how long does delivery take"
```

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `XAI_API_KEY` | (unset) | API key. Only read from the environment. |
| `XAI_BASE_URL` | `https://api.x.ai/v1` | OpenAI-compatible base URL. |
| `XAI_MODEL` | `grok-4` | Chat model name. |

Copy `.env.example` and export the variables before you start the service.
Without a key the service still serves `/ctx`, `/search` and `/expand`; `/ask`
reports that no key is configured instead of reaching out to the network.

## Demo data

`grok_ctx/demo_corpus.py` holds a fictional product line, a short FAQ,
two policy notes, a couple of guide chunks and a handful of notes. Every
company, product and number in it is made up.

## Tests

```bash
python -m pytest -v
ruff check .
```

The suite mocks the model endpoint, so it never calls a real API. The CI
workflow runs the same two commands plus a secret scan.

## License

MIT. See `LICENSE`.
