from linguabit.data_files import REPO_ROOT


def test_agents_md_is_short_and_has_all_rules() -> None:
    text = (REPO_ROOT / "AGENTS.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) <= 60
    for n in range(1, 10):
        assert f"**R{n} " in text, f"R{n} missing"


def test_claude_md_points_to_agents_md() -> None:
    assert "AGENTS.md" in (REPO_ROOT / "CLAUDE.md").read_text(encoding="utf-8")


def test_env_example_has_no_secret_values() -> None:
    secret_keys = {"TELEGRAM_BOT_TOKEN", "ANTHROPIC_API_KEY"}
    for line in (REPO_ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        key, _, value = line.partition("=")
        if key.strip() in secret_keys:
            assert value.strip() == "", key


def test_persona_exists() -> None:
    assert (REPO_ROOT / "brain" / "persona-base.md").is_file()
