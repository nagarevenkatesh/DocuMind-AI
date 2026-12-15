import React, { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import { FileSearch, AlertCircle, FileText } from 'lucide-react';
import SummaryViewer from '../components/Summary/SummaryViewer';
import LoadingSpinner from '../components/Common/LoadingSpinner';
import Button from '../components/Common/Button';
import documentService from '../services/documentService';
import summaryService from '../services/summaryService';

export const SummarizePage = () => {
  const location = useLocation();

  const [documents, setDocuments] = useState([]);
  const [selectedDocId, setSelectedDocId] = useState(
    location.state?.selectedDocId || ''
  );
  const [summaryData, setSummaryData] = useState(null);
  const [section, setSection] = useState('');
  const [detail, setDetail] = useState('detailed');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    const fetchDocs = async () => {
      try {
        const data = await documentService.listDocuments();
        const list = Array.isArray(data)
          ? data
          : Array.isArray(data?.items)
          ? data.items
          : [];
        setDocuments(list);
        if (!selectedDocId && list.length > 0) {
          setSelectedDocId(list[0].document_id);
        }
      } catch (err) {
        console.error('Failed to load documents for summarization:', err);
      }
    };
    fetchDocs();
  }, []);

  const handleSummarize = async () => {
    if (!selectedDocId) return;
    setIsLoading(true);
    setError(null);
    setSummaryData(null);

    try {
      const data = await summaryService.summarizeDocument(selectedDocId, { section, detail });
      setSummaryData(data);
    } catch (err) {
      setError(err.message || 'Summarization failed. Please verify document text.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-5 max-w-5xl mx-auto">
      {/* Selection Form Card */}
      <div className="p-5 surface-card border-slate-800 space-y-3.5">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-indigo-950/60 border border-indigo-800/40 flex items-center justify-center text-indigo-400">
            <FileSearch className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Document Summarization</h3>
            <p className="text-xs text-slate-400">
              Extract structured executive summaries, findings, topics, and risk assessments with source attribution.
            </p>
          </div>
        </div>

        <div className="flex flex-col sm:flex-row items-center gap-2.5 pt-1">
          <div className="flex-1 w-full">
            <select
              value={selectedDocId}
              onChange={(e) => setSelectedDocId(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-indigo-500 font-medium"
            >
              {documents.length === 0 ? (
                <option value="">No documents available. Upload a document first.</option>
              ) : (
                documents.map((doc) => (
                  <option key={doc.document_id} value={doc.document_id}>
                    {doc.original_filename} ({doc.chunk_count} chunks • {doc.file_type?.toUpperCase()})
                  </option>
                ))
              )}
            </select>
          </div>

          <input
            value={section}
            onChange={(event) => setSection(event.target.value)}
            placeholder="Optional section or topic"
            aria-label="Optional section or topic to summarize"
            className="w-full sm:w-52 rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100"
          />
          <select value={detail} onChange={(event) => setDetail(event.target.value)} aria-label="Summary detail level" className="w-full sm:w-32 rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100">
            <option value="concise">Concise</option>
            <option value="detailed">Detailed</option>
          </select>

          <Button
            variant="primary"
            size="md"
            icon={FileSearch}
            onClick={handleSummarize}
            disabled={!selectedDocId || isLoading}
            isLoading={isLoading}
            className="w-full sm:w-auto"
          >
            Generate Summary
          </Button>
        </div>
      </div>

      {/* Loading state indicator */}
      {isLoading && (
        <div className="py-14 text-center surface-card border-slate-800 p-6">
          <LoadingSpinner size="lg" text="Synthesizing structured document summary..." />
          <p className="text-[11px] text-slate-500 mt-1.5">
            Hierarchical map-reduce chunk summarization in progress.
          </p>
        </div>
      )}

      {/* Error state */}
      {error && (
        <div className="p-3.5 rounded-lg bg-rose-950/30 border border-rose-900/40 text-rose-300 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Summary Viewer Display */}
      {summaryData && !isLoading && <SummaryViewer summaryData={summaryData} />}
    </div>
  );
};

export default SummarizePage;
