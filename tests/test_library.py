from io import BytesIO
from types import SimpleNamespace

from pypdf import PdfReader
from backend.app.paper import render
from ai import reliability_analyzer as analyzer


def test_separate_exports():
    items = [SimpleNamespace(variation_question="Explain why x < y & y < z.", answer_key="PRIVATE_KEY")
             for _ in range(20)]
    for answers in (True, False):
        pdf = PdfReader(BytesIO(render(18, items, answers)))
        body = "\n".join(page.extract_text() for page in pdf.pages)
        assert len(pdf.pages) > 1
        assert body.count("PRIVATE_KEY") == (20 if answers else 0)
        assert body.count("Explain why x < y & y < z.") == 20


def test_blind_solution_excludes_answer(monkeypatch):
    prompts = []
    def ask(prompt, **kwargs):
        prompts.append(prompt)
        return "initial solution"
    monkeypatch.setattr(analyzer, "ask_ollama", ask)
    monkeypatch.setattr(analyzer, "validate_report", lambda *args: {})
    analyzer.verify_content("Where is Paris?", "example submission", blind=True)
    assert len(prompts) == 2
    assert "example submission" not in prompts[0]
    assert "initial solution" in prompts[1] and "example submission" in prompts[1]



def test_both_review_steps_use_selected_model(monkeypatch):
    models = []
    def ask(prompt, **kwargs):
        models.append(kwargs.get("model"))
        return "Paris"
    monkeypatch.setattr(analyzer, "ask_ollama", ask)
    monkeypatch.setattr(analyzer, "validate_report", lambda *args: {})
    analyzer.verify_content("Capital of France?", "Paris", blind=True, reviewer="llama3.2:3b")
    assert models == ["llama3.2:3b"] * 2


def test_reviewer_activation_and_aliases(monkeypatch):
    from ai import reviewer
    from unittest.mock import Mock
    response = Mock()
    monkeypatch.setattr(reviewer.requests, "get", lambda *a, **k: response)
    monkeypatch.setattr(reviewer.settings, "ollama_reviewer_model", "llama3.2:3b")
    generator = reviewer.settings.ollama_model
    models = [{"name": generator, "digest": "one"}]
    response.json.return_value = {"models": models}
    assert reviewer.select_reviewer() == generator
    models.append({"name": "llama3.2:3b", "digest": "one"})
    assert reviewer.select_reviewer() == generator
    models[1]["digest"] = "two"
    assert reviewer.select_reviewer() == "llama3.2:3b"
