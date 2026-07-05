from app.services import evaluation as evaluation_service


def test_evaluate_returns_stub_without_transcript():
    result = evaluation_service.evaluate(question="Q", transcript="")
    assert result.model_name == "stub"
    assert result.weak_sentence == ""


def test_model_label_reflects_provider(monkeypatch):
    monkeypatch.setattr(evaluation_service.settings, "eval_provider", "gpt-4o")
    assert evaluation_service._model_label() == "gpt-4o"

    monkeypatch.setattr(evaluation_service.settings, "eval_provider", "ollama")
    monkeypatch.setattr(evaluation_service.settings, "eval_model", "qwen2.5")
    assert evaluation_service._model_label() == "qwen2.5"

    monkeypatch.setattr(evaluation_service.settings, "eval_provider", "claude")
    monkeypatch.setattr(evaluation_service.settings, "eval_model", "claude-sonnet-4-6")
    assert evaluation_service._model_label() == "claude-sonnet-4-6"


def test_evaluate_keeps_weak_sentence_when_it_is_an_exact_substring(monkeypatch):
    transcript = "I once led a project that failed because I didn't ask for help."

    def fake_chat_json(system, user):
        return {
            "star_situation": 10,
            "star_task": 10,
            "star_action": 10,
            "star_result": 10,
            "structure_score": 50,
            "jd_match_score": 50,
            "summary": "Too vague.",
            "rewrite_suggestion": "Be specific about the outcome.",
            "weak_sentence": "I didn't ask for help.",
        }

    monkeypatch.setattr(evaluation_service, "chat_json", fake_chat_json)
    result = evaluation_service.evaluate(question="Tell me about a failure.", transcript=transcript)

    assert result.weak_sentence == "I didn't ask for help."
    assert result.star_total == 40


def test_evaluate_drops_weak_sentence_when_llm_paraphrases_instead_of_quoting(monkeypatch):
    transcript = "I once led a project that failed because I didn't ask for help."

    def fake_chat_json(system, user):
        return {
            "star_situation": 10,
            "star_task": 10,
            "star_action": 10,
            "star_result": 10,
            "structure_score": 50,
            "jd_match_score": 50,
            "summary": "Too vague.",
            "rewrite_suggestion": "Be specific about the outcome.",
            # Paraphrased, not an exact substring of the transcript.
            "weak_sentence": "The candidate refused to ask anyone for assistance.",
        }

    monkeypatch.setattr(evaluation_service, "chat_json", fake_chat_json)
    result = evaluation_service.evaluate(question="Tell me about a failure.", transcript=transcript)

    assert result.weak_sentence == ""
