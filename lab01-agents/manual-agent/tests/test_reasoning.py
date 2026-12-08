from agent import reasoning


def test_client_uses_bounded_http_options(monkeypatch):
    captured = {}
    fake_client = object()

    def create_client(**kwargs):
        captured.update(kwargs)
        return fake_client

    monkeypatch.setattr(reasoning.genai, "Client", create_client)
    monkeypatch.setattr(reasoning, "_client", None)

    assert reasoning.get_client() is fake_client
    options = captured["http_options"]
    assert options.timeout == reasoning.MODEL_TIMEOUT_MS
    assert options.retry_options.attempts == 2
