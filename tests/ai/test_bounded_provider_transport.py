import json

import httpx
import pytest

from app.ai.providers.provider import BoundedGeminiProvider, ProviderFailure


@pytest.mark.parametrize(("kind", "expected"), [
    ("429", "RATE_LIMITED"), ("503", "UNAVAILABLE"), ("timeout", "TIMEOUT"),
    ("malformed", "INVALID_RESPONSE"), ("large", "INVALID_RESPONSE"),
])
def test_bounded_provider_faults_without_retry(monkeypatch, kind, expected):
    calls = []

    def reply(request):
        calls.append(request.url.host)
        assert json.loads(request.content)["generationConfig"]["maxOutputTokens"] == 600
        if kind == "timeout":
            raise httpx.ReadTimeout("synthetic timeout", request=request)
        if kind == "malformed":
            return httpx.Response(200, content=b"{bad")
        if kind == "large":
            return httpx.Response(200, content=b" " * 16385)
        return httpx.Response(int(kind))

    client = httpx.AsyncClient
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: client(transport=httpx.MockTransport(reply), **kwargs))
    with pytest.raises(ProviderFailure) as failure:
        BoundedGeminiProvider("synthetic-key", "gemini-fixture").complete("synthetic package")
    assert failure.value.status == expected
    assert calls == ["generativelanguage.googleapis.com"]
