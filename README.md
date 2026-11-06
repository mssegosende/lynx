# Lynx

Lynx flags fraud, scams and financial exploitation in the bank accounts of older adults. Deterministic rules detect suspicious patterns, an LLM reviews each case against the user's profile, and code decides the action: `alert`, `human_review` or `no_alert`.

Work in progress.

## Run locally

Requires Python 3.12.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
pytest
```

The dataset in `data/` is synthetic and committed. To regenerate it (the output is identical, the seed is fixed):

```bash
python scripts/generate_data.py
```

## Run with Docker

```bash
docker build -t lynx .
docker run --rm lynx
```

The container runs the test suite. It does not need an API key.
