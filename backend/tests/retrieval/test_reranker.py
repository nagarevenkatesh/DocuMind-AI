"""Unit tests for Cross-Encoder Reranker component."""

from app.retrieval.models import RetrievalCandidate
from app.retrieval.reranker import Reranker


class MockCrossEncoderModel:
    """Deterministic mock cross-encoder model."""

    def __init__(self, scores=None):
        self.scores = scores or [0.95, 0.40]

    def predict(self, pairs):
        return self.scores[: len(pairs)]


def test_reranker_reorders_candidates():
    candidates = [
        RetrievalCandidate(
            chunk_id="c1",
            document_id="d1",
        user_id="user-test",
            filename="doc1.txt",
            chunk_index=0,
            content="Passage 1 content.",
            score=0.50,  # Initially ranked lower by fusion
            fusion_score=0.50,
        ),
        RetrievalCandidate(
            chunk_id="c2",
            document_id="d1",
        user_id="user-test",
            filename="doc2.txt",
            chunk_index=0,
            content="Passage 2 content.",
            score=0.80,  # Initially ranked higher by fusion
            fusion_score=0.80,
        ),
    ]

    # Model scores c1 as 0.95 and c2 as 0.20
    mock_model = MockCrossEncoderModel(scores=[0.95, 0.20])
    reranker = Reranker(enabled=True, model_override=mock_model)

    reranked = reranker.rerank(query="Test query", candidates=candidates, top_k=2)

    assert len(reranked) == 2
    assert reranked[0].chunk_id == "c1"  # c1 promoted to top rank
    assert reranked[0].reranker_score == 0.95
    assert reranked[1].chunk_id == "c2"
    assert reranked[1].reranker_score == 0.20


def test_reranker_disabled_fallback():
    candidates = [
        RetrievalCandidate(
            chunk_id="c1",
            document_id="d1",
        user_id="user-test",
            filename="doc1.txt",
            chunk_index=0,
            content="Content 1",
            score=0.90,
            fusion_score=0.90,
        ),
        RetrievalCandidate(
            chunk_id="c2",
            document_id="d1",
        user_id="user-test",
            filename="doc2.txt",
            chunk_index=0,
            content="Content 2",
            score=0.70,
            fusion_score=0.70,
        ),
    ]

    reranker = Reranker(enabled=False)
    results = reranker.rerank(query="Query", candidates=candidates, top_k=1)

    assert len(results) == 1
    assert results[0].chunk_id == "c1"
    assert results[0].reranker_score is None


def test_reranker_empty_candidates():
    reranker = Reranker(enabled=True)
    assert reranker.rerank(query="Query", candidates=[]) == []
