import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  GitCompare,
  CheckCircle2,
  XCircle,
  AlertTriangle,
  Compass,
  ArrowRightLeft,
  Quote,
  FileText,
} from 'lucide-react';
import Badge from '../Common/Badge';

export const ComparisonViewer = ({ comparisonData }) => {
  const navigate = useNavigate();
  if (!comparisonData) return null;

  const {
    document_names = [],
    overall_summary,
    similarities = [],
    differences = [],
    common_topics = [],
    document_a_unique_points = [],
    document_b_unique_points = [],
    conflicts_or_inconsistencies = [],
    important_changes = [],
    sources = [],
    generation_mode = 'llm',
    document_findings = {},
  } = comparisonData;

  const safeDocNames = Array.isArray(document_names) ? document_names : [];
  const safeSimilarities = Array.isArray(similarities) ? similarities : [];
  const safeDifferences = Array.isArray(differences) ? differences : [];
  const safeDocAUnique = Array.isArray(document_a_unique_points) ? document_a_unique_points : [];
  const safeDocBUnique = Array.isArray(document_b_unique_points) ? document_b_unique_points : [];
  const safeConflicts = Array.isArray(conflicts_or_inconsistencies) ? conflicts_or_inconsistencies : [];
  const safeSources = Array.isArray(sources) ? sources : [];

  const docAName = safeDocNames[0] || 'Document A';
  const docBName = safeDocNames[1] || 'Document B';

  return (
    <div className="space-y-4">
      {/* Header comparison overview */}
      <div className="p-4 surface-card border-slate-800 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-purple-950/60 border border-purple-800/40 flex items-center justify-center text-purple-400 shrink-0">
            <GitCompare className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <h3 className="text-xs font-semibold text-slate-100 flex items-center gap-2 flex-wrap truncate">
              <span className="font-mono text-indigo-300">{docAName}</span>
              <ArrowRightLeft className="w-3.5 h-3.5 text-slate-500" />
              <span className="font-mono text-purple-300">{docBName}</span>
            </h3>
            <p className="text-[11px] text-slate-400">Cross-Document Semantic & Factual Analysis</p>
          </div>
        </div>
        <Badge variant="info" size="md">
          {generation_mode === 'extractive_fallback' ? 'LLM unavailable' : `${safeDocNames.length} Documents Compared`}
        </Badge>
      </div>

      {/* Overall Summary Card */}
      {overall_summary && (
        <div className="p-5 surface-card border-slate-800 space-y-2">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-2">
            <FileText className="w-3.5 h-3.5 text-indigo-400" />
            Comparison Overview
          </h4>
          <p className="text-xs text-slate-200 leading-relaxed whitespace-pre-wrap">
            {overall_summary}
          </p>
        </div>
      )}

      {/* Critical Conflicts & Inconsistencies Inspector */}
      {safeConflicts.length > 0 && (
        <div className="p-5 rounded-xl bg-amber-950/20 border border-amber-900/50 space-y-3">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
            <h4 className="text-xs font-semibold uppercase tracking-wider text-amber-400">
              Factual Inconsistencies & Divergent Statements ({safeConflicts.length})
            </h4>
          </div>
          <p className="text-[11px] text-amber-200/80 leading-relaxed">
            The reasoning engine identified divergent numbers, policies, or claims between the documents:
          </p>

          <div className="space-y-2.5 mt-2">
            {safeConflicts.map((conflict, idx) => (
              <div
                key={idx}
                className="p-3.5 rounded-lg bg-slate-950 border border-amber-900/40 text-xs space-y-2"
              >
                {conflict.topic && (
                  <p className="font-semibold text-amber-300 text-xs">{conflict.topic}</p>
                )}
                {conflict.description && (
                  <p className="text-slate-300 text-xs leading-relaxed">{conflict.description}</p>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-slate-850 text-[11px]">
                  {conflict.document_a_statement && (
                    <div className="p-2 rounded bg-slate-900 border border-slate-800">
                      <span className="font-semibold text-indigo-400 block mb-1 font-mono text-[10px]">
                        {docAName}:
                      </span>
                      <p className="text-slate-300">"{conflict.document_a_statement}"</p>
                    </div>
                  )}
                  {conflict.document_b_statement && (
                    <div className="p-2 rounded bg-slate-900 border border-slate-800">
                      <span className="font-semibold text-purple-400 block mb-1 font-mono text-[10px]">
                        {docBName}:
                      </span>
                      <p className="text-slate-300">"{conflict.document_b_statement}"</p>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Similarities & Differences Two-Column Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
        {/* Similarities */}
        <div className="p-4 surface-card border-slate-800 space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-emerald-400 flex items-center gap-1.5">
            <CheckCircle2 className="w-3.5 h-3.5" />
            Shared Points & Overlaps ({safeSimilarities.length})
          </h4>
          {safeSimilarities.length === 0 ? (
            <p className="text-xs text-slate-400">No direct shared points identified.</p>
          ) : (
            <ul className="space-y-1.5 text-xs text-slate-300">
              {safeSimilarities.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-emerald-400 mt-1.5 shrink-0" />
                  <span className="leading-relaxed">{item}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Differences */}
        <div className="p-4 surface-card border-slate-800 space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-rose-400 flex items-center gap-1.5">
            <XCircle className="w-3.5 h-3.5" />
            Key Differences ({safeDifferences.length})
          </h4>
          {safeDifferences.length === 0 ? (
            <p className="text-xs text-slate-400">No significant differences identified.</p>
          ) : (
            <ul className="space-y-1.5 text-xs text-slate-300">
              {safeDifferences.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-rose-400 mt-1.5 shrink-0" />
                  <span className="leading-relaxed">{item}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {Object.keys(document_findings || {}).length > 0 && (
        <section className="p-4 surface-card border-slate-800 space-y-3" aria-label="Findings by document">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300">Findings by document</h4>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {Object.entries(document_findings).map(([documentId, findings]) => {
              const idx = (comparisonData.document_ids || []).indexOf(documentId);
              const name = safeDocNames[idx] || documentId;
              return (
                <div key={documentId} className="rounded-lg border border-slate-800 bg-slate-950 p-3">
                  <h5 className="mb-2 text-xs font-medium text-indigo-300">{name}</h5>
                  <ul className="space-y-1 text-xs text-slate-300">
                    {(Array.isArray(findings) ? findings : []).map((finding, findingIndex) => <li key={findingIndex}>{finding}</li>)}
                  </ul>
                </div>
              );
            })}
          </div>
        </section>
      )}

      {/* Unique Points Two-Column Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
        {/* Doc A Unique */}
        <div className="p-4 surface-card border-slate-800 space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-indigo-400 flex items-center gap-1.5">
            <Compass className="w-3.5 h-3.5" />
            Unique to {docAName} ({safeDocAUnique.length})
          </h4>
          {safeDocAUnique.length === 0 ? (
            <p className="text-xs text-slate-400">No exclusive points recorded.</p>
          ) : (
            <ul className="space-y-1.5 text-xs text-slate-300">
              {safeDocAUnique.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-indigo-400 mt-1.5 shrink-0" />
                  <span className="leading-relaxed">{item}</span>
                </li>
              ))}
            </ul>
          )}
        </div>

        {/* Doc B Unique */}
        <div className="p-4 surface-card border-slate-800 space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-purple-400 flex items-center gap-1.5">
            <Compass className="w-3.5 h-3.5" />
            Unique to {docBName} ({safeDocBUnique.length})
          </h4>
          {safeDocBUnique.length === 0 ? (
            <p className="text-xs text-slate-400">No exclusive points recorded.</p>
          ) : (
            <ul className="space-y-1.5 text-xs text-slate-300">
              {safeDocBUnique.map((item, idx) => (
                <li key={idx} className="flex items-start gap-2">
                  <span className="w-1.5 h-1.5 rounded-full bg-purple-400 mt-1.5 shrink-0" />
                  <span className="leading-relaxed">{item}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>

      {/* Sources & Citations */}
      {safeSources.length > 0 && (
        <div className="p-4 surface-card border-slate-800 space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
            <Quote className="w-3.5 h-3.5 text-indigo-400" />
            Attributed Cross-Document Citations ({safeSources.length})
          </h4>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {safeSources.map((src, idx) => (
              <div
                key={src.chunk_id || idx}
                className="p-2.5 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-300"
              >
                <div className="flex items-center justify-between gap-2 mb-1 text-[11px] text-slate-400">
                  <span className="font-semibold text-slate-200 truncate font-mono text-[11px]">
                    {src.filename || 'Source'}
                  </span>
                  {src.page_number && (
                    <span className="px-1.5 py-0.2 rounded bg-slate-850 border border-slate-800 text-slate-300 text-[10px] font-mono">
                      p. {src.page_number}
                    </span>
                  )}
                </div>
                <p className="font-mono text-[11px] leading-relaxed text-slate-400 line-clamp-2">
                  "{src.snippet || src.content || '...'}"
                </p>
                <button type="button" onClick={() => navigate('/documents', { state: { openDocumentId: src.document_id } })} className="mt-2 text-[11px] text-indigo-300 underline underline-offset-2">Open source</button>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};

export default ComparisonViewer;
