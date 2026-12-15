import React, { useState } from 'react';
import { Search, FileText, LayoutGrid, List, Eye, FileSearch, MessageSquare, Trash2 } from 'lucide-react';
import DocumentCard from './DocumentCard';
import EmptyState from '../Common/EmptyState';
import Input from '../Common/Input';
import Badge from '../Common/Badge';

export const DocumentList = ({
  documents = [],
  onViewDetails,
  onSummarize,
  onChat,
  onDelete,
  onRetry,
  onUploadClick,
}) => {
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedFormat, setSelectedFormat] = useState('ALL');
  const [viewMode, setViewMode] = useState('grid'); // 'grid' | 'table'

  const safeDocs = Array.isArray(documents)
    ? documents
    : Array.isArray(documents?.items)
    ? documents.items
    : [];

  const filteredDocs = safeDocs.filter((doc) => {
    const matchesSearch = doc.original_filename
      ?.toLowerCase()
      .includes(searchQuery.toLowerCase());
    const matchesFormat =
      selectedFormat === 'ALL' ||
      doc.file_type?.toLowerCase() === selectedFormat.toLowerCase();
    return matchesSearch && matchesFormat;
  });

  const formats = ['ALL', 'PDF', 'DOCX', 'TXT', 'MD', 'CSV', 'XLSX', 'PPTX', 'PNG', 'JPG', 'TIFF'];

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
    <div className="space-y-4">
      {/* Search and Filters Controls */}
      <div className="surface-card p-3 sm:p-4 flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="w-full sm:w-72">
          <Input
            id="search-docs"
            placeholder="Search documents by filename..."
            icon={Search}
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>

        <div className="flex items-center justify-between sm:justify-end gap-2 w-full sm:w-auto">
          {/* Format filter tabs */}
          <div className="flex items-center gap-1 overflow-x-auto pb-1 sm:pb-0">
            {formats.map((fmt) => (
              <button
                key={fmt}
                onClick={() => setSelectedFormat(fmt)}
                className={`px-2.5 py-1 rounded-md text-xs font-medium transition-colors ${
                  selectedFormat === fmt
                    ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-850'
                }`}
              >
                {fmt}
              </button>
            ))}
          </div>

          {/* View Mode Toggle */}
          <div className="hidden sm:flex items-center gap-1 border-l border-slate-800 pl-2">
            <button
              onClick={() => setViewMode('grid')}
              className={`p-1.5 rounded-md text-xs transition-colors ${
                viewMode === 'grid' ? 'bg-slate-800 text-slate-100' : 'text-slate-500 hover:text-slate-300'
              }`}
              title="Grid View"
              aria-label="Grid View"
            >
              <LayoutGrid className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setViewMode('table')}
              className={`p-1.5 rounded-md text-xs transition-colors ${
                viewMode === 'table' ? 'bg-slate-800 text-slate-100' : 'text-slate-500 hover:text-slate-300'
              }`}
              title="Table View"
              aria-label="Table View"
            >
              <List className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Content Stream */}
      {filteredDocs.length === 0 ? (
        <EmptyState
          icon={FileText}
          title={searchQuery || selectedFormat !== 'ALL' ? 'No matching documents' : 'No documents ingested yet'}
          description={
            searchQuery || selectedFormat !== 'ALL'
              ? 'Try adjusting your search query or format filter.'
              : 'Upload a document above to parse, chunk, and index for conversational retrieval.'
          }
          actionLabel={!searchQuery && selectedFormat === 'ALL' ? 'Upload Document' : null}
          onAction={onUploadClick}
        />
      ) : viewMode === 'grid' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
          {filteredDocs.map((doc) => (
            <DocumentCard
              key={doc.document_id}
              document={doc}
              onViewDetails={onViewDetails}
              onSummarize={onSummarize}
              onChat={onChat}
              onDelete={onDelete}
              onRetry={onRetry}
            />
          ))}
        </div>
      ) : (
        /* Table View */
        <div className="surface-card border-slate-800 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-slate-300">
              <thead className="text-[11px] font-medium text-slate-400 uppercase tracking-wider bg-slate-950/60 border-b border-slate-800">
                <tr>
                  <th className="py-2.5 px-4">Filename</th>
                  <th className="py-2.5 px-4">Format</th>
                  <th className="py-2.5 px-4">Size</th>
                  <th className="py-2.5 px-4">Chunks</th>
                  <th className="py-2.5 px-4">Status</th>
                  <th className="py-2.5 px-4">Uploaded</th>
                  <th className="py-2.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {filteredDocs.map((doc) => (
                  <tr key={doc.document_id} className="hover:bg-slate-850/60 transition-colors">
                    <td
                      className="py-2.5 px-4 font-medium text-slate-200 max-w-xs truncate cursor-pointer hover:text-indigo-400"
                      onClick={() => onViewDetails(doc.document_id)}
                    >
                      {doc.original_filename}
                    </td>
                    <td className="py-2.5 px-4">{getFormatBadge(doc.file_type)}</td>
                    <td className="py-2.5 px-4 text-slate-400 font-mono text-[11px]">
                      {formatSize(doc.file_size_bytes)}
                    </td>
                    <td className="py-2.5 px-4 text-slate-300 font-mono text-[11px]">
                      {doc.chunk_count || 0}
                    </td>
                    <td className="py-2.5 px-4"><Badge variant={doc.status === 'PROCESSED' ? 'success' : doc.status === 'FAILED' ? 'danger' : 'warning'} size="sm">{doc.status || 'PROCESSED'}</Badge></td>
                    <td className="py-2.5 px-4 text-slate-400 text-[11px]">
                      {formatDate(doc.upload_timestamp)}
                    </td>
                    <td className="py-2.5 px-4 text-right">
                      <div className="flex items-center justify-end gap-1">
                        <button
                          onClick={() => onViewDetails(doc.document_id)}
                          className="p-1 text-slate-400 hover:text-slate-200 hover:bg-slate-800 rounded transition-colors"
                          title="Inspect Details"
                        >
                          <Eye className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => onSummarize(doc.document_id)}
                          disabled={doc.status && doc.status !== 'PROCESSED'}
                          className="p-1 text-slate-400 hover:text-indigo-300 hover:bg-slate-800 rounded transition-colors disabled:text-slate-600 disabled:cursor-not-allowed"
                          title="Summarize"
                        >
                          <FileSearch className="w-3.5 h-3.5" />
                        </button>
                        <button
                          onClick={() => onChat(doc.document_id)}
                          disabled={doc.status && doc.status !== 'PROCESSED'}
                          className="p-1 text-slate-400 hover:text-emerald-300 hover:bg-slate-800 rounded transition-colors disabled:text-slate-600 disabled:cursor-not-allowed"
                          title="Chat"
                        >
                          <MessageSquare className="w-3.5 h-3.5" />
                        </button>
                        {doc.status === 'FAILED' && onRetry && <button onClick={() => onRetry(doc.document_id)} className="p-1 text-amber-300" title="Retry processing" aria-label="Retry processing">↻</button>}
                        <button
                          onClick={() => onDelete(doc.document_id)}
                          className="p-1 text-slate-400 hover:text-rose-400 hover:bg-rose-950/30 rounded transition-colors"
                          title="Delete"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};

export default DocumentList;
