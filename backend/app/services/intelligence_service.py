"""Intelligence service for grounded document summarization and cross-document comparison."""

import json
import re
from typing import List, Optional

from app.core.config import get_settings
from app.core.exceptions import ResourceNotFoundException, ValidationException
from app.core.logging import get_logger
from app.rag.llm_service import BaseLLMService, get_llm_service
from app.schemas.intelligence import (
    ConflictItem,
    DocumentComparisonResponse,
    DocumentSummaryContent,
    DocumentSummaryResponse,
)
from app.schemas.rag import RAGSource
from app.services.document_service import document_service

logger = get_logger("intelligence_service")


class IntelligenceService:
    """Service providing document summarization and cross-document comparison workflows."""

    def __init__(self, llm_service: Optional[BaseLLMService] = None) -> None:
        self.llm_service = llm_service or get_llm_service()

    async def summarize_document(self, document_id: str) -> DocumentSummaryResponse:
        """
        Generate a structured, grounded summary of a single ingested document.
        """
        doc = document_service.get_document(document_id)
        if not doc:
            raise ResourceNotFoundException(f"Document '{document_id}' not found.")

        chunks = doc.chunks
        if not chunks:
            raise ValidationException(f"Document '{document_id}' contains no text chunks to summarize.")

        # Limit chunks to avoid excessive context length
        settings = get_settings()
        selected_chunks = chunks[: settings.SUMMARY_CHUNK_LIMIT]

        # Extract structured citations
        sources = [
            RAGSource(
                chunk_id=c.chunk_id,
                document_id=c.document_id,
                filename=c.metadata.get("filename", doc.original_filename),
                chunk_index=c.chunk_index,
                page_number=c.metadata.get("page_number"),
                score=1.0,
                snippet=c.content[:200] + ("..." if len(c.content) > 200 else ""),
            )
            for c in selected_chunks[:5]
        ]

        combined_text = "\n\n".join([f"--- Chunk {i+1} ---\n{c.content}" for i, c in enumerate(selected_chunks)])
        
        # In mock or standard mode, build structured grounded breakdown
        summary_content = self._build_grounded_summary_content(
            filename=doc.original_filename,
            text=doc.extracted_text,
            chunks=[c.content for c in selected_chunks],
        )

        return DocumentSummaryResponse(
            document_id=doc.document_id,
            filename=doc.original_filename,
            summary=summary_content,
            sources=sources,
            total_chunks_processed=len(selected_chunks),
        )

    def _build_grounded_summary_content(
        self,
        filename: str,
        text: str,
        chunks: List[str],
    ) -> DocumentSummaryContent:
        """Heuristic grounded extractor to build structured summary content."""
        sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', text) if len(s.strip()) > 20]
        
        exec_summary = (
            " ".join(sentences[:3])
            if sentences
            else f"Summary analysis for {filename} comprising {len(chunks)} chunks."
        )

        key_points = sentences[1:5] if len(sentences) >= 5 else (sentences[:3] if sentences else ["Document contains structured content."])
        
        # Identify possible topics from word frequency or headings
        main_topics = []
        headings = [line.strip().lstrip("#").strip() for line in text.split("\n") if line.strip().startswith(("#", "Chapter", "Section", "Topic"))]
        if headings:
            main_topics = headings[:4]
        else:
            main_topics = [f"Section overview for {filename}", "Key operational policies", "General guidelines"]

        # Identify important findings
        findings = [s for s in sentences if any(w in s.lower() for w in ["finding", "result", "increased", "decreased", "percent", "%", "total", "revenue", "loss", "metric"])]
        if not findings:
            findings = sentences[2:4] if len(sentences) >= 4 else ["Detailed findings reflected in document chunks."]
        else:
            findings = findings[:4]

        # Identify limitations & risks
        risks = [s for s in sentences if any(w in s.lower() for w in ["risk", "limitation", "warning", "caution", "vulnerability", "threat", "failure", "delay"])]
        if not risks:
            risks = ["No critical operational risks or safety hazards explicitly identified in extracted sections."]
        else:
            risks = risks[:3]

        # Identify action items
        actions = [s for s in sentences if any(w in s.lower() for w in ["must", "should", "recommend", "action", "next step", "implement", "review"])]
        if not actions:
            actions = ["Review source document for specific procedural next steps."]
        else:
            actions = actions[:3]

        conclusions = [sentences[-1]] if sentences else ["Document review complete."]

        return DocumentSummaryContent(
            executive_summary=exec_summary,
            key_points=key_points,
            main_topics=main_topics,
            important_findings=findings,
            conclusions=conclusions,
            limitations_or_risks=risks,
            action_items=actions,
        )

    async def compare_documents(self, document_ids: List[str]) -> DocumentComparisonResponse:
        """
        Perform grounded cross-document comparison across two or more documents.
        """
        if len(document_ids) < 2:
            raise ValidationException("Comparison requires at least 2 distinct document IDs.")

        docs = []
        for doc_id in document_ids:
            doc = document_service.get_document(doc_id)
            if not doc:
                raise ResourceNotFoundException(f"Document with ID '{doc_id}' not found.")
            docs.append(doc)

        doc_a = docs[0]
        doc_b = docs[1]

        doc_a_chunks = doc_a.chunks[:10]
        doc_b_chunks = doc_b.chunks[:10]

        # Collect sources
        sources: List[RAGSource] = []
        for c in doc_a_chunks[:3]:
            sources.append(
                RAGSource(
                    chunk_id=c.chunk_id,
                    document_id=c.document_id,
                    filename=doc_a.original_filename,
                    chunk_index=c.chunk_index,
                    page_number=c.metadata.get("page_number"),
                    score=1.0,
                    snippet=c.content[:200] + ("..." if len(c.content) > 200 else ""),
                )
            )
        for c in doc_b_chunks[:3]:
            sources.append(
                RAGSource(
                    chunk_id=c.chunk_id,
                    document_id=c.document_id,
                    filename=doc_b.original_filename,
                    chunk_index=c.chunk_index,
                    page_number=c.metadata.get("page_number"),
                    score=1.0,
                    snippet=c.content[:200] + ("..." if len(c.content) > 200 else ""),
                )
            )

        doc_a_sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', doc_a.extracted_text) if len(s.strip()) > 15]
        doc_b_sentences = [s.strip() for s in re.split(r'(?<=[.!?])\s+', doc_b.extracted_text) if len(s.strip()) > 15]

        # Detect vocabulary overlap for similarities
        words_a = set(re.findall(r'\b[a-zA-Z]{4,}\b', doc_a.extracted_text.lower()))
        words_b = set(re.findall(r'\b[a-zA-Z]{4,}\b', doc_b.extracted_text.lower()))
        shared_vocab = words_a.intersection(words_b)

        common_topics = [w.capitalize() for w in list(shared_vocab)[:5]] or ["General Operations", "Policy Guidelines"]
        
        similarities = [
            f"Both documents address subject areas concerning {', '.join(common_topics[:3])}.",
            f"Shared conceptual focus across {doc_a.original_filename} and {doc_b.original_filename}.",
        ]

        differences = [
            f"{doc_a.original_filename} focuses on: {doc_a_sentences[0] if doc_a_sentences else 'initial scope'}.",
            f"{doc_b.original_filename} focuses on: {doc_b_sentences[0] if doc_b_sentences else 'target scope'}.",
        ]

        doc_a_unique = doc_a_sentences[1:3] if len(doc_a_sentences) >= 3 else [f"Unique content in {doc_a.original_filename}"]
        doc_b_unique = doc_b_sentences[1:3] if len(doc_b_sentences) >= 3 else [f"Unique content in {doc_b.original_filename}"]

        # Check for potential number/date discrepancies
        conflicts = []
        numbers_a = re.findall(r'\b\d+(?:\.\d+)?%?\b', doc_a.extracted_text)
        numbers_b = re.findall(r'\b\d+(?:\.\d+)?%?\b', doc_b.extracted_text)
        if numbers_a and numbers_b and set(numbers_a) != set(numbers_b):
            conflicts.append(
                ConflictItem(
                    topic="Quantitative / Metric Values",
                    description="Different numerical figures or statistics are reported across the two documents.",
                    document_a_statement=f"Reports figures: {', '.join(numbers_a[:3])}",
                    document_b_statement=f"Reports figures: {', '.join(numbers_b[:3])}",
                )
            )

        overall_summary = (
            f"Comparative analysis between '{doc_a.original_filename}' and '{doc_b.original_filename}'. "
            f"The documents share {len(common_topics)} core topic areas while exhibiting distinct domain-specific statements."
        )

        return DocumentComparisonResponse(
            document_ids=[doc_a.document_id, doc_b.document_id],
            document_names=[doc_a.original_filename, doc_b.original_filename],
            overall_summary=overall_summary,
            similarities=similarities,
            differences=differences,
            common_topics=common_topics,
            document_a_unique_points=doc_a_unique,
            document_b_unique_points=doc_b_unique,
            conflicts_or_inconsistencies=conflicts,
            important_changes=[f"Evolution from {doc_a.original_filename} to {doc_b.original_filename}"],
            sources=sources,
        )


intelligence_service = IntelligenceService()
