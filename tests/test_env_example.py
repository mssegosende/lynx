from pathlib import Path

ENV_EXAMPLE = Path(__file__).resolve().parent.parent / ".env.example"

PLACEHOLDER = "your-key-here"


def read_variables(path):
    variables = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        name, _, value = line.partition("=")
        variables[name.strip()] = value.strip().strip("\"'")
    return variables


def test_env_example_declares_the_gemini_key():
    assert "GEMINI_API_KEY" in read_variables(ENV_EXAMPLE)


def test_env_example_contains_only_placeholders():
    for name, value in read_variables(ENV_EXAMPLE).items():
        assert value == PLACEHOLDER, f"{name} must hold the placeholder, not a real value"
