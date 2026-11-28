import os
from pathlib import Path
from openai import OpenAI

PROJECT_ROOT = Path(__file__).resolve().parent.parent

CLI_PATH = PROJECT_ROOT / "otb.py"

SKILL_PATH = (
    PROJECT_ROOT / "skills" /
    "opentenbase-ops" / "SKILL.md"
)

COMMANDS_PATH = (
    PROJECT_ROOT / "skills" /
    "opentenbase-ops" /
    "references" / "COMMANDS.md"
)


def load_env_file():
    env_file = PROJECT_ROOT / ".env"

    if not env_file.exists():
        return

    with open(env_file, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            if "=" not in line:
                continue

            key, value = line.split("=", 1)

            key = key.strip()
            value = value.strip()

            if (
                len(value) >= 2
                and value[0] == value[-1]
                and value[0] in ("'", '"')
            ):
                value = value[1:-1]

            if key and not os.environ.get(key):
                os.environ[key] = value


load_env_file()

MODEL = os.getenv(
    "DEEPSEEK_MODEL",
    "deepseek-flash"
)


def create_client():

    api_key = os.getenv("DEEPSEEK_API_KEY")

    if not api_key:
        raise RuntimeError(
            "DEEPSEEK_API_KEY is not configured"
        )

    return OpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com",
        timeout=60.0
    )
