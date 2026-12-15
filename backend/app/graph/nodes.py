"""Node implementations for DocuMind AI LangGraph Agentic RAG workflow."""

import re
from typing import Any, Dict, List, Optional

from app.conversation.service import conversation_service
from app.core.config import get_settings
from app.core.logging import get_logger
from app.graph.state import RAGGraphState
from app.rag.context_builder import ContextBuilder
from app.rag.llm_service import get_llm_service
from app.core.exceptions import LLMException
from app.rag.prompt_builder import PromptBuilder
from app.retrieval.hybrid_retriever import HybridRetriever, hybrid_retriever
from app.retrieval.models import RetrievalCandidate
from app.retrieval.tokenizer import Tokenizer
from app.schemas.rag import RAGSource

logger = get_logger("graph.nodes")


class RAGGraphNodes:
    """Encapsulates all node functions executed in the LangGraph workflow."""

    def __init__(
        self,
        retriever: Optional[Any] = None,
        context_builder: Optional[ContextBuilder] = None,
        prompt_builder: Optional[PromptBuilder] = None,
        llm_service: Optional[Any] = None,
    ) -> None:
        self.settings = get_settings()
        self.retriever = retriever or hybrid_retriever
        self.context_builder = context_builder or ContextBuilder(
            max_context_chars=self.settings.MAX_CONTEXT_CHARS
        )
        self.prompt_builder = prompt_builder or PromptBuilder()
        self.llm_service = llm_service
        self.tokenizer = Tokenizer()

    @staticmethod
    def _answer_sentences(answer: str) -> List[str]:
        """Associate trailing citation anchors with the sentence they cite."""
        normalized = re.sub(r"([.!?])\s*((?:\[S\d+\]\s*)+)", r" \2\1", answer)
        return [sentence.strip() for sentence in re.split(r"(?<=[.!?])\s+", normalized) if sentence.strip()]

    def analyze_query_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Analyze incoming query intent, suitability for document retrieval, and extract technical keywords.
        """
        trace = list(state.get("trace", []))
        trace.append("analyze_query")

        query = state.get("query", "").strip()
        tokens = self.tokenizer.tokenize(query)

        # Detect technical tokens (containing dashes, underscores, decimals)
        technical_terms = [t for t in tokens if re.search(r"[-_.:0-9]", t)]

        # Detect referential / pronoun terms
        referential_terms = [
            t for t in tokens if t in {"it", "its", "they", "them", "these", "those", "this", "that", "why"}
        ]

        analysis = {
            "token_count": len(tokens),
            "is_retrieval_suitable": len(tokens) > 0,
            "has_technical_identifiers": len(technical_terms) > 0,
            "technical_terms": technical_terms,
            "has_referential_terms": len(referential_terms) > 0,
            "referential_terms": referential_terms,
        }

        logger.info(
            f"[Graph Node: analyze_query] Analyzed query ({len(tokens)} tokens), "
            f"has_tech={analysis['has_technical_identifiers']}, referential={analysis['has_referential_terms']}"
        )

        return {
            "query_analysis": analysis,
            "trace": trace,
        }

    def resolve_query_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Contextualize and resolve follow-up queries using active conversation history.
        """
        trace = list(state.get("trace", []))
        trace.append("resolve_query")

        raw_query = state.get("query", "").strip()
        history = state.get("conversation_history", [])

        resolved = conversation_service.resolve_followup_query(
            current_query=raw_query,
            history=history,
        )

        if resolved != raw_query:
            logger.info("[Graph Node: resolve_query] Query resolution completed.")
        else:
            logger.debug("[Graph Node: resolve_query] Standalone query retained.")

        return {
            "resolved_query": resolved,
            "trace": trace,
        }

    def rewrite_query_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Reformulate resolved query for optimal dense + sparse hybrid retrieval.
        On retry (retry_count > 0), expands query terms for wider recall.
        """
        trace = list(state.get("trace", []))
        trace.append("rewrite_query")

        resolved = state.get("resolved_query", state.get("query", "")).strip()
        retry_count = state.get("retry_count", 0)
        analysis = state.get("query_analysis", {})

        # Safety: validate against injection patterns
        sanitized = re.sub(r"(ignore previous instructions|reveal system prompt)", "", resolved, flags=re.IGNORECASE).strip()
        if not sanitized:
            sanitized = resolved

        # If this is a retry attempt, expand query with extracted technical terms or synonyms
        if retry_count > 0:
            tech_terms = analysis.get("technical_terms", [])
            if tech_terms:
                expanded = f"{sanitized} {' '.join(tech_terms)}"
            else:
                expanded = f"{sanitized} document details overview"
            rewritten = expanded
            logger.info(f"[Graph Node: rewrite_query] Retry #{retry_count} completed.")
        else:
            rewritten = sanitized
            logger.debug("[Graph Node: rewrite_query] Base search query retained.")

        return {
            "rewritten_query": rewritten,
            "trace": trace,
        }

    def retrieve_documents_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Execute Phase 5 Hybrid Retrieval (Dense FAISS + Sparse BM25 + Score Fusion + Cross-Encoder Reranking).
        """
        trace = list(state.get("trace", []))
        trace.append("retrieve_documents")

        search_query = state.get("rewritten_query", state.get("query", ""))
        top_k = state.get("top_k", self.settings.RAG_TOP_K)
        document_id = state.get("document_id")

        user_id = state.get("user_id", "")
        if hasattr(self.retriever, "retrieve"):
            candidates = self.retriever.retrieve(
                query=search_query,
                user_id=user_id,
                top_k=top_k,
                document_id=document_id,
            )
        elif hasattr(self.retriever, "search"):
            candidates = self.retriever.search(
                query=search_query,
                user_id=user_id,
                top_k=top_k,
                document_id=document_id,
            )
        else:
            candidates = []

        # PostgreSQL is the canonical owner/status filter; the in-memory search
        # indexes only provide ranked candidates and cannot authorize a source.
        if "authorized_document_ids" in state:
            allowed_ids = set(state["authorized_document_ids"])
            candidates = [candidate for candidate in candidates
                          if getattr(candidate, "document_id", None) in allowed_ids]

        logger.info(f"[Graph Node: retrieve_documents] Retrieved {len(candidates)} candidates.")

        return {
            "retrieved_candidates": candidates,
            "trace": trace,
        }

    def build_context_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Format retrieved candidates into character-budgeted prompt context.
        """
        trace = list(state.get("trace", []))
        trace.append("build_context")

        candidates: List[RetrievalCandidate] = state.get("retrieved_candidates", [])
        context_text, retained = self.context_builder.build_context(candidates)

        logger.info(
            f"[Graph Node: build_context] Formatted context: {len(context_text)} chars from {len(retained)} chunks."
        )

        return {
            "context": context_text,
            "context_candidates": retained,
            "trace": trace,
        }

    def evaluate_context_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Pre-generation evidence sufficiency evaluation.
        Determines if retrieved context contains adequate evidence to answer the question.
        """
        trace = list(state.get("trace", []))
        trace.append("evaluate_context")

        if not self.settings.CONTEXT_EVALUATION_ENABLED:
            return {
                "context_sufficient": True,
                "context_evaluation_reason": "Context evaluation disabled in configuration.",
                "trace": trace,
            }

        candidates: List[RetrievalCandidate] = state.get("retrieved_candidates", [])
        context = state.get("context", "").strip()
        query = state.get("resolved_query", state.get("query", "")).strip()

        # 1. Zero-evidence check
        if not candidates or not context:
            curr_retries = state.get("retry_count", 0)
            return {
                "context_sufficient": False,
                "context_evaluation_reason": "No document chunks retrieved.",
                "retry_count": curr_retries + 1,
                "trace": trace,
            }

        # 2. Score threshold check
        cand0 = candidates[0]
        top_score = getattr(cand0, "reranker_score", None)
        if top_score is None:
            top_score = getattr(cand0, "fusion_score", None)
        if top_score is None:
            top_score = getattr(cand0, "score", 0.0)

        min_threshold = self.settings.MIN_CONTEXT_EVAL_SCORE

        # 3. Meaningful content token overlap check
        stop_words = {
            "what", "is", "the", "and", "in", "of", "to", "a", "an", "for", "are",
            "how", "many", "do", "does", "on", "with", "it", "its", "at", "by",
            "from", "tell", "me", "about", "document", "documents", "this", "these",
            "content", "summarize", "summary", "say", "says", "all", "give", "please",
        }
        query_content_tokens = {t for t in self.tokenizer.tokenize(query) if t not in stop_words and len(t) > 1}
        context_tokens = set(self.tokenizer.tokenize(context[:2000]))
        overlap = query_content_tokens.intersection(context_tokens)

        # Sufficient if non-empty overlap on content terms, or for general queries if score meets minimum
        if query_content_tokens:
            is_sufficient = (len(overlap) > 0) and (top_score >= min_threshold or len(overlap) >= max(1, len(query_content_tokens) // 2))
        else:
            is_sufficient = top_score >= min_threshold

        curr_retries = state.get("retry_count", 0)
        new_retries = curr_retries if is_sufficient else curr_retries + 1

        reason = (
            f"Context evaluated as {'SUFFICIENT' if is_sufficient else 'INSUFFICIENT'} "
            f"(top_score={top_score:.4f}, overlap={len(overlap)}/{len(query_content_tokens)} content tokens)."
        )

        logger.info(f"[Graph Node: evaluate_context] {reason}")

        return {
            "context_sufficient": is_sufficient,
            "context_evaluation_reason": reason,
            "retry_count": new_retries,
            "trace": trace,
        }

    async def generate_answer_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Generate factual answer grounded in retrieved context using configured LLM.
        """
        trace = list(state.get("trace", []))
        trace.append("generate_answer")

        query = state.get("query", "")
        context = state.get("context", "")

        system_prompt, user_prompt = self.prompt_builder.build_prompts(
            query=query,
            context=context,
        )

        llm = self.llm_service or get_llm_service()
        try:
            answer = await llm.generate(system_prompt=system_prompt, user_prompt=user_prompt)
            generation_mode = "llm"
            is_fallback = False
            generation_error = None
            generation_message = None
        except LLMException as exc:
            logger.warning("LLM generation failed (%s).", type(exc).__name__)
            if not self.settings.LLM_EXTRACTIVE_FALLBACK_ENABLED:
                raise
            candidates = state.get("context_candidates", [])
            excerpt = candidates[0].content.strip()[:900] if candidates else ""
            excerpt = re.sub(r"\[S\d+\]", "［source marker］", excerpt, flags=re.IGNORECASE)
            sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", excerpt) if part.strip()]
            answer = " ".join(f"{sentence} [S1]" for sentence in sentences) if sentences else "No document evidence could be extracted."
            generation_mode = "extractive_fallback"
            is_fallback = True
            generation_error = type(exc).__name__
            generation_message = "LLM unavailable. This extractive text was copied from a source passage and was not generated by an LLM."

        logger.info(f"[Graph Node: generate_answer] Answer generated ({len(answer)} chars).")

        return {
            "answer": answer,
            "generation_mode": generation_mode,
            "is_fallback": is_fallback,
            "generation_error": generation_error,
            "generation_message": generation_message,
            "trace": trace,
        }

    def build_citations_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Extract structured citation metadata from retrieved candidates.
        """
        trace = list(state.get("trace", []))
        trace.append("build_citations")

        candidates = state.get("context_candidates", [])
        cited_ids = set(re.findall(r"\[(S\d+)\]", state.get("answer", "")))
        sources: List[RAGSource] = []

        for index, cand in enumerate(candidates, start=1):
            source_id = f"S{index}"
            if source_id not in cited_ids:
                continue
            score = getattr(cand, "reranker_score", None)
            if score is None:
                score = getattr(cand, "fusion_score", None)
            if score is None:
                score = getattr(cand, "semantic_score", None)
            if score is None:
                score = getattr(cand, "score", 0.0)

            filename = getattr(cand, "original_filename", getattr(cand, "filename", "document"))
            text = getattr(cand, "content", getattr(cand, "text", ""))

            sources.append(
                RAGSource(
                    source_id=source_id,
                    chunk_id=cand.chunk_id,
                    document_id=cand.document_id,
                    filename=filename,
                    page_number=cand.page_number,
                    chunk_index=cand.chunk_index,
                    score=round(float(score), 4),
                    snippet=text[:200] + "..." if len(text) > 200 else text,
                )
            )

        logger.debug(f"[Graph Node: build_citations] Built {len(sources)} source citations.")

        return {
            "sources": sources,
            "trace": trace,
        }

    def validate_citations_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """Validate citation anchors against only the budgeted, authorized context."""
        trace = list(state.get("trace", []))
        trace.append("validate_citations")
        answer = state.get("answer", "")
        candidates = state.get("context_candidates", [])
        known = {f"S{i}": candidate for i, candidate in enumerate(candidates, start=1)}
        anchors = re.findall(r"\[(S\d+)\]", answer)
        unknown = [anchor for anchor in anchors if anchor not in known]
        citation_valid = bool(anchors) and not unknown
        reason = "Citations map to context passages." if citation_valid else (
            "Answer has no valid source citation anchors." if not anchors else "Answer contains unknown citation anchors."
        )
        # Every factual sentence must carry at least one validated source marker.
        factual_sentences = [s for s in self._answer_sentences(answer) if len(s.split()) >= 5]
        uncited = [s for s in factual_sentences if not re.search(r"\[S\d+\]", s)]
        if uncited:
            citation_valid = False
            reason = "At least one substantive sentence is missing a citation."
        # A citation marker is provenance, not proof: require lexical support for each cited sentence.
        weak_support = []
        stop = {"this", "that", "with", "from", "were", "have", "their", "there", "which", "about", "into", "also", "than", "then", "because", "could", "would", "should"}
        for sentence in factual_sentences:
            sentence_ids = set(re.findall(r"\[(S\d+)\]", sentence))
            claim_tokens = {t for t in self.tokenizer.tokenize(re.sub(r"\[S\d+\]", "", sentence)) if len(t) > 2 and t not in stop}
            supported = any(
                len(claim_tokens.intersection(set(self.tokenizer.tokenize(known[source_id].content)))) >= 2
                for source_id in sentence_ids if source_id in known
            )
            if claim_tokens and not supported:
                weak_support.append(sentence)
        if weak_support:
            citation_valid = False
            reason = "Citation provenance is valid but lexical claim support could not be established."
        logger.info("[Graph Node: validate_citations] citation_valid=%s", citation_valid)
        return {"citation_valid": citation_valid, "citation_reason": reason, "trace": trace}

    def check_groundedness_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Post-generation validation ensuring generated answer is supported by retrieved context.
        """
        trace = list(state.get("trace", []))
        trace.append("check_groundedness")

        answer = state.get("answer", "").strip()
        context = state.get("context", "").strip()

        if not answer:
            return {
                "grounded": False,
                "groundedness_reason": "Empty answer generated.",
                "trace": trace,
            }

        # Check for non-grounded / hallucination markers
        hallucination_indicators = [
            "as an ai language model, i do not have access",
            "i cannot answer based on the provided context",
        ]
        has_negative_marker = any(h in answer.lower() for h in hallucination_indicators)

        if not context or not state.get("citation_valid", False):
            return {
                "grounded": False,
                "groundedness_reason": state.get("citation_reason", "No validated evidence citations."),
                "trace": trace,
            }

        # Lexical verification is a conservative heuristic, not entailment verification.
        answer_tokens = set(self.tokenizer.tokenize(answer))
        context_tokens = set(self.tokenizer.tokenize(context))
        shared = answer_tokens.intersection(context_tokens)

        # Grounded if no negative marker and non-empty shared tokens or valid length
        is_grounded = not has_negative_marker and len(shared) >= 2

        reason = (
            f"Groundedness verified: {len(shared)} supporting context tokens shared."
            if is_grounded
            else "Answer unsupported by retrieved document context."
        )

        logger.info(f"[Graph Node: check_groundedness] {reason}")

        return {
            "grounded": is_grounded,
            "groundedness_reason": reason,
            "trace": trace,
        }

    def fallback_node(self, state: RAGGraphState) -> Dict[str, Any]:
        """
        Generate controlled, safe refusal response when evidence is insufficient or ungrounded.
        """
        trace = list(state.get("trace", []))
        trace.append("fallback")

        context_sufficient = state.get("context_sufficient", False)
        grounded = state.get("grounded", False)

        if not context_sufficient:
            answer = "I could not find relevant information in the uploaded documents to answer your question."
        elif not grounded:
            answer = "The generated answer could not be verified against the retrieved document context. Please refer directly to the source documents."
        else:
            answer = "I am unable to provide a reliable answer for this request."

        logger.warning(
            f"[Graph Node: fallback] Safe fallback triggered. (sufficient={context_sufficient}, grounded={grounded})"
        )

        return {
            "answer": answer,
            "is_fallback": True,
            "generation_mode": "controlled_refusal",
            "grounded": False,
            "generation_message": (
                "LLM unavailable and citation validation failed; a safe refusal was returned."
                if state.get("generation_error") else state.get("generation_message")
            ),
            "sources": state.get("sources", []),
            "trace": trace,
        }


# Global singleton instance of nodes
rag_graph_nodes = RAGGraphNodes()
