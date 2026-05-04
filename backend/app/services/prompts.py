from pathlib import Path
from string import Template


PROMPT_DIR = Path(__file__).resolve().parents[1] / "ai" / "prompts"


def load_prompt(name: str) -> str:
    path = PROMPT_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"Prompt template not found: {name}")
    return path.read_text(encoding="utf-8")


def render_prompt(name: str, **values: object) -> str:
    template = Template(load_prompt(name))
    normalized = {key: "" if value is None else str(value) for key, value in values.items()}
    return template.safe_substitute(normalized)
