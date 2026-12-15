import React from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FileText,
  ListChecks,
  Compass,
  Lightbulb,
  CheckCircle2,
  AlertTriangle,
  ArrowRightCircle,
  Quote,
} from 'lucide-react';
import Badge from '../Common/Badge';

export const SummaryViewer = ({ summaryData }) => {
  const navigate = useNavigate();
  if (!summaryData) return null;

  const { filename, summary = {}, sources = [], total_chunks_processed = 0, generation_mode = 'llm' } = summaryData;

  const safeSources = Array.isArray(sources) ? sources : [];

  const sections = [
    {
      title: 'Key Points',
      icon: ListChecks,
      items: summary.key_points,
      color: 'text-indigo-400',
    },
    {
      title: 'Main Topics',
      icon: Compass,
      items: summary.main_topics,
      color: 'text-sky-400',
    },
    {
      title: 'Important Findings',
      icon: Lightbulb,
      items: summary.important_findings,
      color: 'text-amber-400',
    },
    {
      title: 'Conclusions',
      icon: CheckCircle2,
      items: summary.conclusions,
      color: 'text-emerald-400',
    },
    {
      title: 'Limitations & Risks',
      icon: AlertTriangle,
      items: summary.limitations_or_risks,
      color: 'text-rose-400',
    },
    {
      title: 'Action Items',
      icon: ArrowRightCircle,
      items: summary.action_items,
      color: 'text-purple-400',
    },
    { title: 'Key Entities', icon: Compass, items: summary.key_entities, color: 'text-cyan-400' },
    { title: 'Important Dates', icon: CheckCircle2, items: summary.important_dates, color: 'text-blue-400' },
    { title: 'Important Figures', icon: Lightbulb, items: summary.important_figures, color: 'text-orange-400' },
  ];

  return (
    <div className="space-y-4">
      {/* Header Info Banner */}
      <div className="p-4 surface-card border-slate-800 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3">
        <div className="flex items-center gap-2.5 min-w-0">
          <div className="w-8 h-8 rounded-lg bg-indigo-950/60 border border-indigo-800/40 flex items-center justify-center text-indigo-400 shrink-0">
            <FileText className="w-4 h-4" />
          </div>
          <div className="min-w-0">
            <h3 className="text-xs font-semibold text-slate-100 truncate">{filename || 'Document Summary'}</h3>
            <p className="text-[11px] text-slate-400">
              {generation_mode === 'extractive_fallback' ? 'Extractive source passages' : 'LLM analysis with source checks'} across {total_chunks_processed} chunks
            </p>
          </div>
        </div>
        <Badge variant="primary" size="md">
          {generation_mode === 'extractive_fallback' ? 'Extractive fallback' : 'LLM summary'}
        </Badge>
      </div>

      {/* Executive Summary Card */}
      {summary.executive_summary && (
        <div className="p-5 surface-card border-slate-800 space-y-2">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-2">
            <FileText className="w-3.5 h-3.5 text-indigo-400" />
            Executive Summary
          </h4>
          <p className="text-xs text-slate-200 leading-relaxed whitespace-pre-wrap">
            {summary.executive_summary}
          </p>
        </div>
      )}

      {/* Structured Sections Grid */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
        {sections.map((sec, idx) => {
          if (!sec.items || !Array.isArray(sec.items) || sec.items.length === 0) return null;
          const Icon = sec.icon;
          return (
            <div
              key={idx}
              className="p-4 surface-card border-slate-800 flex flex-col justify-between"
            >
              <div>
                <h4
                  className={`text-xs font-semibold uppercase tracking-wider ${sec.color} flex items-center gap-1.5 mb-2.5`}
                >
                  <Icon className="w-3.5 h-3.5" />
                  {sec.title} ({sec.items.length})
                </h4>
                <ul className="space-y-1.5 text-xs text-slate-300">
                  {sec.items.map((item, itemIdx) => (
                    <li key={itemIdx} className="flex items-start gap-2">
                      <span className="w-1.5 h-1.5 rounded-full bg-slate-500 mt-1.5 shrink-0" />
                      <span className="leading-relaxed">{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          );
        })}
      </div>

      {/* Sources / Citations */}
      {safeSources.length > 0 && (
        <div className="p-4 surface-card border-slate-800 space-y-2.5">
          <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-300 flex items-center gap-1.5">
            <Quote className="w-3.5 h-3.5 text-indigo-400" />
            Attributed Document Sources ({safeSources.length})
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

export default SummaryViewer;
