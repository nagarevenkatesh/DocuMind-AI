import React, { useState, useEffect } from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import { FileText, AlertCircle } from 'lucide-react';
import DocumentUpload from '../components/Documents/DocumentUpload';
import DocumentList from '../components/Documents/DocumentList';
import DocumentDetailsModal from '../components/Documents/DocumentDetailsModal';
import Modal from '../components/Common/Modal';
import Button from '../components/Common/Button';
import LoadingSpinner from '../components/Common/LoadingSpinner';
import documentService from '../services/documentService';

export const DocumentsPage = () => {
  const navigate = useNavigate();
  const location = useLocation();

  const [documents, setDocuments] = useState([]);
  const [loading, setLoading] = useState(true);
  const [selectedDocId, setSelectedDocId] = useState(null);
  const [detailsModalOpen, setDetailsModalOpen] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [docToDelete, setDocToDelete] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);
  const [actionError, setActionError] = useState(null);

  const fetchDocuments = async () => {
    try {
      setLoading(true);
      const data = await documentService.listDocuments();
      const list = Array.isArray(data)
        ? data
        : Array.isArray(data?.items)
        ? data.items
        : [];
      setDocuments(list);
    } catch (err) {
      console.error('Failed to load documents:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchDocuments();
  }, []);

  useEffect(() => {
    const openDocumentId = location.state?.openDocumentId;
    if (openDocumentId) {
      setSelectedDocId(openDocumentId);
      setDetailsModalOpen(true);
      navigate(location.pathname, { replace: true, state: null });
    }
  }, [location.pathname, location.state, navigate]);

  const handleViewDetails = (documentId) => {
    setSelectedDocId(documentId);
    setDetailsModalOpen(true);
  };

  const handleSummarize = (documentId) => {
    navigate('/summarize', { state: { selectedDocId: documentId } });
  };

  const handleChat = (documentId) => {
    navigate('/chat', { state: { selectedDocId: documentId } });
  };

  const handleRetry = async (documentId) => {
    setActionError(null);
    try {
      await documentService.retryDocument(documentId);
      await fetchDocuments();
    } catch (err) {
      setActionError(err.message || 'Document processing retry failed.');
    }
  };

  const handleDeletePrompt = (documentId) => {
    const doc = documents.find((d) => d.document_id === documentId);
    setDocToDelete(doc || { document_id: documentId });
    setDeleteError(null);
    setDeleteModalOpen(true);
  };

  const handleConfirmDelete = async () => {
    if (!docToDelete) return;
    setIsDeleting(true);
    setDeleteError(null);
    try {
      await documentService.deleteDocument(docToDelete.document_id);
      setDocuments((prev) => prev.filter((d) => d.document_id !== docToDelete.document_id));
      setDeleteModalOpen(false);
      setDocToDelete(null);
    } catch (err) {
      setDeleteError(err.message || 'Failed to delete document. Please try again.');
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Upload Box */}
      <DocumentUpload
        onUploadSuccess={() => {
          fetchDocuments();
        }}
      />

      {actionError && <div role="alert" className="p-3 rounded-lg bg-rose-950/30 border border-rose-900/40 text-rose-300 text-xs">{actionError}</div>}

      {/* Documents List & Management Header */}
      <div>
        <div className="flex items-center justify-between mb-3.5">
          <h3 className="text-xs font-semibold text-slate-100 flex items-center gap-2">
            <FileText className="w-4 h-4 text-slate-400" />
            Ingested Documents Repository
            <span className="text-slate-500 font-mono font-normal">({documents.length})</span>
          </h3>
        </div>

        {loading ? (
          <div className="py-16 flex items-center justify-center surface-card">
            <LoadingSpinner size="lg" text="Loading ingested documents..." />
          </div>
        ) : (
          <DocumentList
            documents={documents}
            onViewDetails={handleViewDetails}
            onSummarize={handleSummarize}
            onChat={handleChat}
            onDelete={handleDeletePrompt}
            onRetry={handleRetry}
            onUploadClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}
          />
        )}
      </div>

      {/* Document Inspection Modal */}
      <DocumentDetailsModal
        isOpen={detailsModalOpen}
        onClose={() => {
          setDetailsModalOpen(false);
          setSelectedDocId(null);
        }}
        documentId={selectedDocId}
      />

      {/* Confirm Deletion Modal */}
      <Modal
        isOpen={deleteModalOpen}
        onClose={() => {
          if (!isDeleting) setDeleteModalOpen(false);
        }}
        title="Confirm Document Deletion"
        maxWidth="max-w-md"
      >
        <div className="space-y-3.5">
          <p className="text-xs text-slate-300 leading-relaxed">
            Are you sure you want to permanently delete{' '}
            <span className="font-semibold text-white font-mono">
              '{docToDelete?.original_filename || 'this document'}'
            </span>
            ? This action will remove its metadata and purge all vector embeddings from the FAISS index.
          </p>

          {deleteError && (
            <div className="p-2.5 rounded-lg bg-rose-950/30 border border-rose-900/40 text-rose-300 text-xs flex items-center gap-2">
              <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
              <span>{deleteError}</span>
            </div>
          )}

          <div className="flex items-center justify-end gap-2 pt-3 border-t border-slate-800">
            <Button
              variant="secondary"
              size="sm"
              onClick={() => setDeleteModalOpen(false)}
              disabled={isDeleting}
            >
              Cancel
            </Button>
            <Button
              variant="danger"
              size="sm"
              onClick={handleConfirmDelete}
              isLoading={isDeleting}
            >
              Delete Permanently
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
};

export default DocumentsPage;
