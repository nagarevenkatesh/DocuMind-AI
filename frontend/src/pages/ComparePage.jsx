import React, { useState, useEffect } from 'react';
import { GitCompare, AlertCircle, ArrowRightLeft } from 'lucide-react';
import ComparisonViewer from '../components/Compare/ComparisonViewer';
import LoadingSpinner from '../components/Common/LoadingSpinner';
import Button from '../components/Common/Button';
import documentService from '../services/documentService';
import comparisonService from '../services/comparisonService';

export const ComparePage = () => {
  const [documents, setDocuments] = useState([]);
  const [docAId, setDocAId] = useState('');
  const [docBId, setDocBId] = useState('');
  const [comparisonData, setComparisonData] = useState(null);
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
        if (list.length >= 2) {
          setDocAId(list[0].document_id);
          setDocBId(list[1].document_id);
        } else if (list.length === 1) {
          setDocAId(list[0].document_id);
        }
      } catch (err) {
        console.error('Failed to load documents for comparison:', err);
      }
    };
    fetchDocs();
  }, []);

  const handleCompare = async () => {
    if (!docAId || !docBId) {
      setError('Please select two distinct documents for comparison.');
      return;
    }
    if (docAId === docBId) {
      setError('Please select two different documents to perform a cross-comparison.');
      return;
    }

    setIsLoading(true);
    setError(null);
    setComparisonData(null);

    try {
      const data = await comparisonService.compareDocuments([docAId, docBId]);
      setComparisonData(data);
    } catch (err) {
      setError(err.message || 'Comparison failed. Please verify document contents.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="space-y-5 max-w-5xl mx-auto">
      {/* Document Selectors Header Card */}
      <div className="p-5 surface-card border-slate-800 space-y-3.5">
        <div className="flex items-center gap-2.5">
          <div className="w-8 h-8 rounded-lg bg-purple-950/60 border border-purple-800/40 flex items-center justify-center text-purple-400">
            <GitCompare className="w-4 h-4" />
          </div>
          <div>
            <h3 className="text-sm font-semibold text-slate-100">Cross-Document Comparison</h3>
            <p className="text-xs text-slate-400">
              Align topics, identify similarities and differences, and detect factual conflicts across documents.
            </p>
          </div>
        </div>

        {/* Side-by-side Selectors */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 pt-1">
          {/* Document A Selector */}
          <div>
            <label className="block text-[11px] font-medium text-indigo-300 mb-1">
              Document A (Baseline)
            </label>
            <select
              value={docAId}
              onChange={(e) => setDocAId(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-indigo-500 font-medium"
            >
              <option value="">Select Document A...</option>
              {documents.map((doc) => (
                <option key={doc.document_id} value={doc.document_id}>
                  {doc.original_filename} ({doc.chunk_count} chunks)
                </option>
              ))}
            </select>
          </div>

          {/* Document B Selector */}
          <div>
            <label className="block text-[11px] font-medium text-purple-300 mb-1">
              Document B (Comparison Target)
            </label>
            <select
              value={docBId}
              onChange={(e) => setDocBId(e.target.value)}
              className="w-full rounded-lg bg-slate-950 border border-slate-800 px-3 py-2 text-xs text-slate-100 focus:outline-none focus:border-indigo-500 font-medium"
            >
              <option value="">Select Document B...</option>
              {documents.map((doc) => (
                <option key={doc.document_id} value={doc.document_id}>
                  {doc.original_filename} ({doc.chunk_count} chunks)
                </option>
              ))}
            </select>
          </div>
        </div>

        <div className="flex justify-end pt-1">
          <Button
            variant="primary"
            size="md"
            icon={ArrowRightLeft}
            onClick={handleCompare}
            disabled={!docAId || !docBId || docAId === docBId || isLoading}
            isLoading={isLoading}
            className="w-full sm:w-auto"
          >
            Run Comparison
          </Button>
        </div>
      </div>

      {/* Loading state indicator */}
      {isLoading && (
        <div className="py-14 text-center surface-card border-slate-800 p-6">
          <LoadingSpinner size="lg" text="Aligning document topics, detecting conflicts, and comparing claims..." />
        </div>
      )}

      {/* Error state */}
      {error && (
        <div className="p-3.5 rounded-lg bg-rose-950/30 border border-rose-900/40 text-rose-300 text-xs flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Comparison Viewer Display */}
      {comparisonData && !isLoading && (
        <ComparisonViewer comparisonData={comparisonData} />
      )}
    </div>
  );
};

export default ComparePage;
