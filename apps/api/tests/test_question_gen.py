from app.services import question_gen


def test_returns_defaults_when_no_job_context_given():
    assert question_gen.generate_questions("", "") == question_gen.DEFAULT_QUESTIONS


def test_returns_defaults_without_llm_key_even_with_job_context():
    # No ANTHROPIC_API_KEY/OPENAI_API_KEY in test env -> LLMNotConfigured -> fallback.
    result = question_gen.generate_questions("Backend Engineer", "Build scalable APIs.")
    assert result == question_gen.DEFAULT_QUESTIONS


def test_uses_llm_generated_questions_when_available(monkeypatch):
    def fake_chat_json(system, user):
        return {
            "questions": [
                "Tell me about yourself.",
                "Describe a time you disagreed with a teammate.",
                "Describe a time you failed and what you learned.",
                "How would you design a rate limiter for our public API?",
                "Why do you want to join this team?",
            ]
        }

    monkeypatch.setattr(question_gen, "chat_json", fake_chat_json)
    result = question_gen.generate_questions("Backend Engineer", "Build a rate-limited public API.")

    assert len(result) == 5
    assert "How would you design a rate limiter for our public API?" in result


def test_falls_back_to_defaults_when_llm_returns_duplicates(monkeypatch):
    def fake_chat_json(system, user):
        # Only 3 unique questions after dedup — not enough for a real set.
        return {
            "questions": [
                "Tell me about yourself.",
                "Tell me about yourself.",
                "tell me about yourself.",
                "Why this role?",
                "",
            ]
        }

    monkeypatch.setattr(question_gen, "chat_json", fake_chat_json)
    result = question_gen.generate_questions("PM", "Own the roadmap.")

    assert result == question_gen.DEFAULT_QUESTIONS


def test_dedupe_is_case_insensitive_and_drops_blanks():
    result = question_gen._dedupe(["A", "a", " ", "B", "b ", ""])
    assert result == ["A", "B"]
