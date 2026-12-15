import React, { useState, useEffect } from 'react';
import { FileText, Hash, Calendar, Layers, Check, Copy, FileCode, AlertCircle } from 'lucide-react';
import Modal from '../Common/Modal';
import LoadingSpinner from '../Common/LoadingSpinner';
import Badge from '../Common/Badge';
import documentService from '../../services/documentService';

export const DocumentDetailsModal = ({ documentId, isOpen, onClose }) => {
  const [document, setDocument] = useState(null);
  const [versions, setVersions] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [copiedChunkId, setCopiedChunkId] = useState(null);
  const [activeTab, setActiveTab] = useState('chunks'); // 'chunks' | 'raw_text'

  useEffect(() => {
    if (isOpen && documentId) {
      const fetchDoc = async () => {
        setLoading(true);
        setError(null);
        try {
          const [data, versionData] = await Promise.all([
            documentService.getDocument(documentId),
            documentService.getDocumentVersions(documentId),
          ]);
          setDocument(data);
          setVersions(versionData?.items || []);
        } catch (err) {
          setError(err.message || 'Failed to load document details.');
        } finally {
          setLoading(false);
        }
      };
      fetchDoc();
    } else {
      setDocument(null);
      setVersions([]);
      setActiveTab('chunks');
    }
  }, [isOpen, documentId]);

  const copyText = (text, id) => {
    navigator.clipboard.writeText(text);
    setCopiedChunkId(id);
    setTimeout(() => setCopiedChunkId(null), 2000);
  };

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={document ? document.original_filename : 'Document Inspection'}
      maxWidth="max-w-3xl"
    >
      {loading ? (
        <div className="py-12">
          <LoadingSpinner text="Loading vector chunks and extraction metadata..." />
        </div>
      ) : error ? (
        <div className="p-3.5 bg-rose-950/30 border border-rose-900/40 text-rose-300 text-xs rounded-lg flex items-center gap-2">
          <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
          <span>{error}</span>
        </div>
      ) : document ? (
        <div className="space-y-4 max-h-[72vh] overflow-y-auto pr-1">
          {/* Metadata Card */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 p-3.5 rounded-lg bg-slate-950 border border-slate-800 text-xs">
            <div>
              <p className="text-[11px] text-slate-400 font-medium">Processing</p>
              <p className={`font-semibold mt-0.5 ${document.status === 'PROCESSED' ? 'text-emerald-300' : 'text-amber-300'}`}>{document.status || 'PROCESSED'} · v{document.version_number || 1}</p>
            </div>
            <div>
              <p className="text-[11px] text-slate-400 font-medium">Document ID</p>
              <p className="font-mono text-slate-200 mt-0.5 truncate text-[11px]" title={document.document_id}>
                {document.document_id}
              </p>
            </div>
            <div>
              <p className="text-[11px] text-slate-400 font-medium">Format</p>
              <p className="font-semibold text-slate-200 mt-0.5 uppercase font-mono">{document.file_type}</p>
            </div>
            <div>
              <p className="text-[11px] text-slate-400 font-medium">File Size</p>
              <p className="font-semibold text-slate-200 mt-0.5 font-mono">
                {(document.file_size_bytes / 1024).toFixed(1)} KB
              </p>
            </div>
            <div>
              <p className="text-[11px] text-slate-400 font-medium">Total Chunks</p>
              <p className="font-semibold text-indigo-400 mt-0.5 font-mono">{document.chunk_count || 0}</p>
            </div>
          </div>

          {document.failure_reason && <div role="alert" className="p-3 rounded-lg bg-rose-950/30 border border-rose-900/40 text-rose-300 text-xs">Processing failed ({document.failure_reason}). Use Retry processing from the document list after reviewing the original file.</div>}
          {document.metadata?.quality_warnings?.length > 0 && <div className="p-3 rounded-lg bg-amber-950/20 border border-amber-900/40 text-amber-200 text-xs"><p className="font-semibold mb-1">Extraction warnings</p><ul className="list-disc pl-4 space-y-1">{document.metadata.quality_warnings.map((warning) => <li key={warning}>{warning}</li>)}</ul></div>}
          {versions.length > 1 && <section className="p-3 rounded-lg bg-slate-950 border border-slate-800"><h4 className="text-xs font-semibold text-slate-200 mb-2">Version history</h4><ol className="space-y-1.5">{versions.map((version) => <li key={version.document_id} className="flex items-center justify-between text-[11px] text-slate-300"><span>v{version.version_number} · {version.file_type.toUpperCase()} · {new Date(version.upload_timestamp).toLocaleDateString()}</span><Badge variant={version.status === 'PROCESSED' ? 'success' : version.status === 'FAILED' ? 'danger' : 'warning'} size="sm">{version.status}</Badge></li>)}</ol></section>}

          {/* Tab Navigation */}
          <div className="flex items-center gap-2 border-b border-slate-800 pb-2">
            <button
              onClick={() => setActiveTab('chunks')}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                activeTab === 'chunks'
                  ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30'
                  : 'text-slate-400 hover:text-slate-200 hover:bg-slate-850'
              }`}
            >
              Indexed Chunks ({document.chunks?.length || 0})
            </button>
            {document.extracted_text_preview && (
              <button
                onClick={() => setActiveTab('raw_text')}
                className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                  activeTab === 'raw_text'
                    ? 'bg-indigo-600/20 text-indigo-300 border border-indigo-500/30'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-850'
                }`}
              >
                Extracted Text Preview
              </button>
            )}
          </div>

          {/* Tab Content: Extracted Text */}
          {activeTab === 'raw_text' && document.extracted_text_preview && (
            <div className="p-3.5 rounded-lg bg-slate-950 border border-slate-800 text-xs text-slate-300 font-mono leading-relaxed whitespace-pre-wrap max-h-80 overflow-y-auto">
              {document.extracted_text_preview}
            </div>
          )}

          {/* Tab Content: Generated Chunks List */}
          {activeTab === 'chunks' && (
            <div className="space-y-2.5">
              {(!document.chunks || document.chunks.length === 0) ? (
                <p className="text-xs text-slate-400 py-4 text-center">No chunks indexed for this document.</p>
              ) : (
                document.chunks.map((chunk, idx) => (
                  <div
                    key={chunk.chunk_id || idx}
                    className="p-3 rounded-lg bg-slate-950/80 border border-slate-800 text-xs text-slate-300 group"
                  >
                    <div className="flex items-center justify-between mb-2 pb-1.5 border-b border-slate-850 text-slate-400 text-[11px]">
                      <span className="font-semibold font-mono text-indigo-400">
                        Chunk #{chunk.chunk_index !== undefined ? chunk.chunk_index + 1 : idx + 1}
                      </span>
                      <div className="flex items-center gap-2">
                        {chunk.metadata?.page_number && (
                          <span className="px-1.5 py-0.2 rounded bg-slate-850 border border-slate-800 text-slate-300 font-mono text-[10px]">
                            Page {chunk.metadata.page_number}
                          </span>
                        )}
                        <span className="font-mono text-[10px] text-slate-500">
                          {chunk.token_count || chunk.content?.split(/\s+/).length || 0} tokens
                        </span>
                        <button
                          onClick={() => copyText(chunk.content, chunk.chunk_id || idx)}
                          className="p-1 hover:text-slate-100 text-slate-400 rounded transition-colors"
                          title="Copy chunk content"
                          aria-label="Copy chunk content"
                        >
                          {copiedChunkId === (chunk.chunk_id || idx) ? (
                            <Check className="w-3.5 h-3.5 text-emerald-400" />
                          ) : (
                            <Copy className="w-3.5 h-3.5" />
                          )}
                        </button>
                      </div>
                    </div>
                    <p className="font-sans leading-relaxed text-slate-200 whitespace-pre-wrap">{chunk.content}</p>
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      ) : null}
    </Modal>
  );
};

export default DocumentDetailsModal;
