"""Unit tests for the explainable lexical tokenizer."""

from app.retrieval.tokenizer import tokenize


def test_tokenizer_lowercasing_and_whitespace():
    text = "  Hello World! This Is A Test.  "
    tokens = tokenize(text)
    assert tokens == ["hello", "world", "this", "is", "a", "test"]


def test_tokenizer_preserves_technical_identifiers():
    text = "Review policy HR-2026-17 and benchmark v1.5 with score 98.5%."
    tokens = tokenize(text)
    assert "hr-2026-17" in tokens
    assert "v1.5" in tokens
    assert "98.5" in tokens


def test_tokenizer_empty_and_none_input():
    assert tokenize("") == []
    assert tokenize("   ") == []
    assert tokenize(None) == []


def test_tokenizer_numeric_and_alphanumeric_tokens():
    text = "Section 4.2: Article 100 on IndexFlatIP_384."
    tokens = tokenize(text)
    assert "section" in tokens
    assert "4.2" in tokens
    assert "article" in tokens
    assert "100" in tokens
    assert "indexflatip_384" in tokens
