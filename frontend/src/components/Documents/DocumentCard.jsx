import React from 'react';
import { FileText, Calendar, Hash, Eye, Trash2, FileSearch, MessageSquare, RotateCcw } from 'lucide-react';
import Badge from '../Common/Badge';

export const DocumentCard = ({
  document,
  onViewDetails,
  onSummarize,
  onChat,
  onDelete,
  onRetry,
}) => {
  const getFormatBadge = (type) => {
    switch (type?.toLowerCase()) {
      case 'pdf':
        return <Badge variant="danger" size="sm">PDF</Badge>;
      case 'docx':
        return <Badge variant="primary" size="sm">DOCX</Badge>;
      case 'csv':
        return <Badge variant="success" size="sm">CSV</Badge>;
      case 'md':
        return <Badge variant="warning" size="sm">MD</Badge>;
      default:
        return <Badge variant="default" size="sm">{type?.toUpperCase() || 'TXT'}</Badge>;
    }
  };

  const formatSize = (bytes) => {
    if (!bytes) return '0 B';
    const kb = bytes / 1024;
    if (kb < 1024) return `${kb.toFixed(1)} KB`;
    return `${(kb / 1024).toFixed(1)} MB`;
  };

  const formatDate = (dateStr) => {
    if (!dateStr) return 'N/A';
    try {
      return new Date(dateStr).toLocaleDateString(undefined, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
      });
    } catch {
      return dateStr;
    }
  };

  return (
    <div className="surface-card p-4 flex flex-col justify-between hover:border-slate-700 transition-colors">
      <div>
        {/* Top Header */}
        <div className="flex items-start justify-between gap-2.5">
          <div className="flex items-center gap-2.5 min-w-0">
            <div className="w-8 h-8 rounded-lg bg-slate-850 border border-slate-800 flex items-center justify-center text-slate-400 shrink-0">
              <FileText className="w-4 h-4" />
            </div>
            <div className="min-w-0">
              <h4
                className="text-xs font-semibold text-slate-100 truncate hover:text-indigo-400 cursor-pointer transition-colors"
                onClick={() => onViewDetails(document.document_id)}
                title={document.original_filename}
              >
                {document.original_filename}
              </h4>
              <p className="text-[11px] text-slate-400 font-mono mt-0.5">
                {formatSize(document.file_size_bytes)}
              </p>
            </div>
          </div>
          <div className="shrink-0">{getFormatBadge(document.file_type)}</div>
        </div>

        {/* Metadata info */}
        <div className="mt-3.5 grid grid-cols-2 gap-2 text-[11px] text-slate-400 pt-2.5 border-t border-slate-800/80">
          <div className="col-span-2 flex items-center gap-1.5">
            <Badge variant={document.status === 'PROCESSED' ? 'success' : document.status === 'FAILED' ? 'danger' : 'warning'} size="sm">
              {document.status || 'PROCESSED'}
            </Badge>
            <span>Version {document.version_number || 1}</span>
            {document.quality_warnings?.length > 0 && <span className="text-amber-300">Extraction warning</span>}
          </div>
          <div className="flex items-center gap-1.5">
            <Hash className="w-3.5 h-3.5 text-slate-500" />
            <span className="font-mono">{document.chunk_count || 0} chunks</span>
          </div>
          <div className="flex items-center gap-1.5">
            <Calendar className="w-3.5 h-3.5 text-slate-500" />
            <span>{formatDate(document.upload_timestamp)}</span>
          </div>
        </div>
      </div>

      {/* Action buttons */}
      <div className="mt-4 pt-2.5 border-t border-slate-800/80 flex items-center justify-between gap-1.5">
        <div className="flex items-center gap-1">
          {document.status === 'FAILED' && onRetry && (
            <button onClick={() => onRetry(document.document_id)} className="p-1.5 text-amber-300 hover:bg-amber-950/30 rounded-md" title="Retry processing" aria-label="Retry processing">
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
          )}
          <button
            onClick={() => onViewDetails(document.document_id)}
            className="p-1.5 text-slate-400 hover:text-slate-200 hover:bg-slate-850 rounded-md text-xs font-medium flex items-center gap-1 transition-colors"
            title="Inspect Chunks & Metadata"
            aria-label="Inspect Document"
          >
            <Eye className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => onSummarize(document.document_id)}
            disabled={document.status && document.status !== 'PROCESSED'}
            className={`p-1.5 rounded-md text-xs font-medium flex items-center gap-1 transition-colors ${document.status && document.status !== 'PROCESSED' ? 'text-slate-600 cursor-not-allowed' : 'text-slate-400 hover:text-indigo-300 hover:bg-slate-850'}`}
            title="Generate Summary"
            aria-label="Summarize Document"
          >
            <FileSearch className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={() => onChat(document.document_id)}
            disabled={document.status && document.status !== 'PROCESSED'}
            className={`p-1.5 rounded-md text-xs font-medium flex items-center gap-1 transition-colors ${document.status && document.status !== 'PROCESSED' ? 'text-slate-600 cursor-not-allowed' : 'text-slate-400 hover:text-emerald-300 hover:bg-slate-850'}`}
            title="Chat with Document"
            aria-label="Chat with Document"
          >
            <MessageSquare className="w-3.5 h-3.5" />
          </button>
        </div>

        <button
          onClick={() => onDelete(document.document_id)}
          className="p-1.5 text-slate-400 hover:text-rose-400 hover:bg-rose-950/30 rounded-md transition-colors"
          title="Delete Document"
          aria-label="Delete Document"
        >
          <Trash2 className="w-3.5 h-3.5" />
        </button>
      </div>
    </div>
  );
};

export default DocumentCard;
