import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { FileText, ChevronDown, ChevronUp, Quote, Copy, Check, ExternalLink } from 'lucide-react';
import Badge from '../Common/Badge';

export const SourceCitation = ({ sources = [] }) => {
  const navigate = useNavigate();
  const [isOpen, setIsOpen] = useState(true);
  const [copiedIdx, setCopiedIdx] = useState(null);

  if (!sources || sources.length === 0) return null;

  const copySnippet = (text, idx, e) => {
    e.stopPropagation();
    navigator.clipboard.writeText(text);
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 2000);
  };

  return (
    <div className="mt-3.5 pt-3 border-t border-slate-800/80">
      <button
        onClick={() => setIsOpen(!isOpen)}
        className="flex items-center justify-between w-full text-xs font-medium text-slate-400 hover:text-slate-200 transition-colors py-1 group"
        aria-expanded={isOpen}
      >
        <div className="flex items-center gap-1.5">
          <Quote className="w-3.5 h-3.5 text-indigo-400" />
          <span className="font-semibold text-slate-300">
            Referenced source passages ({sources.length})
          </span>
          <span className="text-[11px] text-slate-500 font-normal hidden sm:inline">
            • Inspectable provenance
          </span>
        </div>
        <div className="flex items-center gap-1 text-[11px] text-slate-500 group-hover:text-slate-300">
          <span>{isOpen ? 'Collapse' : 'View sources'}</span>
          {isOpen ? (
            <ChevronUp className="w-3.5 h-3.5 text-slate-400" />
          ) : (
            <ChevronDown className="w-3.5 h-3.5 text-slate-400" />
          )}
        </div>
      </button>

      {isOpen && (
        <div className="mt-2.5 space-y-2">
          {sources.map((src, idx) => {
            const snippetText = src.snippet || src.content || '';
            const matchPercent = src.score !== undefined ? Math.round(src.score * 100) : null;

            return (
              <div
                key={src.chunk_id || idx}
                className="p-3 rounded-lg bg-slate-950/90 border border-slate-800 text-xs text-slate-300 transition-all hover:border-slate-700"
              >
                {/* Header: Document name + page + relevance */}
                <div className="flex items-center justify-between gap-2 mb-2 pb-1.5 border-b border-slate-850 text-xs">
                  <div className="flex items-center gap-1.5 font-medium min-w-0">
                    {src.source_id && <Badge variant="primary" size="sm">[{src.source_id}]</Badge>}
                    <FileText className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
                    <span className="text-slate-200 font-medium truncate font-sans text-xs">
                      {src.filename || 'Document'}
                    </span>
                  </div>

                  <div className="flex items-center gap-1.5 shrink-0">
                    {src.chunk_index !== undefined && <span className="text-[10px] text-slate-500">Chunk {src.chunk_index + 1}</span>}
                    {src.page_number && (
                      <span className="px-1.5 py-0.5 rounded bg-slate-850 border border-slate-800 text-slate-300 text-[10px] font-mono">
                        Page {src.page_number}
                      </span>
                    )}
                    {matchPercent !== null && (
                      <Badge
                        variant={matchPercent >= 70 ? 'success' : 'primary'}
                        size="sm"
                      >
                        {matchPercent}% relevance
                      </Badge>
                    )}
                    <button
                      onClick={(e) => copySnippet(snippetText, idx, e)}
                      className="p-1 rounded text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors"
                      title="Copy excerpt"
                    >
                      {copiedIdx === idx ? (
                        <Check className="w-3 h-3 text-emerald-400" />
                      ) : (
                        <Copy className="w-3 h-3" />
                      )}
                    </button>
                  </div>
                </div>

                {/* Excerpt text with clear quotation styling */}
                <div className="relative pl-3 border-l-2 border-indigo-500/40 text-slate-300 text-[12px] leading-relaxed">
                  <p className="italic">
                    "{snippetText || 'Relevant passage excerpt...'}"
                  </p>
                </div>
                {src.document_id && (
                  <button
                    type="button"
                    onClick={() => navigate('/documents', { state: { openDocumentId: src.document_id } })}
                    className="mt-2 text-[11px] text-indigo-300 hover:text-indigo-200 underline underline-offset-2"
                    aria-label={`Open source document ${src.filename || ''}`}
                  >
                    Open source document
                  </button>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default SourceCitation;
