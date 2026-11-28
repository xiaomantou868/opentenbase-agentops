from agent.config import SKILL_PATH, COMMANDS_PATH


def load_skill_context():

    documents = []

    files = [
        ("OpenTenBase Skill", SKILL_PATH),
        ("OpenTenBase CLI Reference", COMMANDS_PATH)
    ]

    for title, path in files:

        if not path.exists():
            raise FileNotFoundError(
                "Skill file not found: {}".format(path)
            )

        content = path.read_text(
            encoding="utf-8"
        )

        documents.append(
            "# {}\n\n{}".format(title, content)
        )

    return "\n\n".join(documents)
