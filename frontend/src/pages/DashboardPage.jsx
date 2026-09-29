import React, { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  FileText,
  MessageSquare,
  FileSearch,
  GitCompare,
  UploadCloud,
  Layers,
  ArrowRight,
  Cpu,
  Database,
  Plus,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import documentService from '../services/documentService';
import conversationService from '../services/conversationService';
import LoadingSpinner from '../components/Common/LoadingSpinner';
import Button from '../components/Common/Button';
import Badge from '../components/Common/Badge';

export const DashboardPage = () => {
  const { currentUser } = useAuth();
  const navigate = useNavigate();

  const [documents, setDocuments] = useState([]);
  const [conversations, setConversations] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let isMounted = true;
    const fetchDashboardData = async () => {
      try {
        const [docsRes, convsRes] = await Promise.allSettled([
          documentService.listDocuments(),
          conversationService.listConversations(),
        ]);

        if (isMounted) {
          if (docsRes.status === 'fulfilled') {
            const rawDocs = docsRes.value;
            const docList = Array.isArray(rawDocs)
              ? rawDocs
              : Array.isArray(rawDocs?.items)
              ? rawDocs.items
              : [];
            setDocuments(docList);
          }
          if (convsRes.status === 'fulfilled') {
            const rawConvs = convsRes.value;
            const convList = Array.isArray(rawConvs)
              ? rawConvs
              : Array.isArray(rawConvs?.conversations)
              ? rawConvs.conversations
              : [];
            setConversations(convList);
          }
        }
      } catch (err) {
        console.error('Error fetching dashboard summary:', err);
      } finally {
        if (isMounted) setLoading(false);
      }
    };

    fetchDashboardData();
    return () => {
      isMounted = false;
    };
  }, []);

  const totalChunks = documents.reduce((sum, doc) => sum + (Number(doc.chunk_count) || 0), 0);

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

  if (loading) {
    return (
      <div className="py-20 flex items-center justify-center">
        <LoadingSpinner size="lg" text="Loading platform status..." />
      </div>
    );
  }

  const username = currentUser?.email ? currentUser.email.split('@')[0] : 'Engineer';

  return (
    <div className="space-y-6">
      {/* Welcome & Context Header */}
      <div className="surface-card p-5 sm:p-6 border-slate-800">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <div className="flex items-center gap-2 mb-1.5">
              <span className="text-[11px] font-mono font-medium px-2 py-0.5 rounded bg-indigo-950/80 text-indigo-300 border border-indigo-800/40">
                WORKSPACE OVERVIEW
              </span>
            </div>
            <h1 className="text-lg font-bold text-slate-100 tracking-tight">
              Welcome back, {username}
            </h1>
            <p className="text-xs text-slate-400 mt-1 max-w-2xl leading-relaxed">
              DocuMind AI provides hybrid retrieval (FAISS vector + BM25 keyword), cross-encoder reranking, and LangGraph multi-turn conversational agents to reason over your documents.
            </p>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <Button
              variant="primary"
              size="sm"
              icon={UploadCloud}
              onClick={() => navigate('/documents')}
            >
              Upload Document
            </Button>
            <Button
              variant="secondary"
              size="sm"
              icon={MessageSquare}
              onClick={() => navigate('/chat')}
            >
              New Chat
            </Button>
          </div>
        </div>
      </div>

      {/* Real Statistics Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3.5">
        {/* Metric 1: Documents */}
        <div className="surface-card p-4 border-slate-800 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium text-slate-400">Ingested Documents</p>
            <p className="text-xl font-bold text-slate-100 mt-1 font-mono">{documents.length}</p>
          </div>
          <div className="w-9 h-9 rounded-lg bg-slate-850 border border-slate-800 flex items-center justify-center text-indigo-400">
            <FileText className="w-4 h-4" />
          </div>
        </div>

        {/* Metric 2: Chunks */}
        <div className="surface-card p-4 border-slate-800 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium text-slate-400">Indexed Vector Chunks</p>
            <p className="text-xl font-bold text-slate-100 mt-1 font-mono">{totalChunks}</p>
          </div>
          <div className="w-9 h-9 rounded-lg bg-slate-850 border border-slate-800 flex items-center justify-center text-emerald-400">
            <Layers className="w-4 h-4" />
          </div>
        </div>

        {/* Metric 3: Active Conversations */}
        <div className="surface-card p-4 border-slate-800 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium text-slate-400">Active Conversations</p>
            <p className="text-xl font-bold text-slate-100 mt-1 font-mono">{conversations.length}</p>
          </div>
          <div className="w-9 h-9 rounded-lg bg-slate-850 border border-slate-800 flex items-center justify-center text-sky-400">
            <MessageSquare className="w-4 h-4" />
          </div>
        </div>

        {/* Metric 4: RAG Engine */}
        <div className="surface-card p-4 border-slate-800 flex items-center justify-between">
          <div>
            <p className="text-[11px] font-medium text-slate-400">Retrieval Pipeline</p>
            <p className="text-xs font-semibold text-slate-200 mt-1 font-mono">Hybrid (FAISS+BM25)</p>
          </div>
          <div className="w-9 h-9 rounded-lg bg-slate-850 border border-slate-800 flex items-center justify-center text-amber-400">
            <Cpu className="w-4 h-4" />
          </div>
        </div>
      </div>

      {/* Quick Access Module Navigation */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-3.5">
        <div
          onClick={() => navigate('/documents')}
          className="surface-card surface-hover p-4 cursor-pointer flex flex-col justify-between"
        >
          <div>
            <div className="flex items-center justify-between mb-2">
              <div className="w-8 h-8 rounded-lg bg-indigo-950/60 border border-indigo-800/40 flex items-center justify-center text-indigo-400">
                <UploadCloud className="w-4 h-4" />
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-slate-500" />
            </div>
            <h3 className="text-xs font-semibold text-slate-100">Document Management</h3>
            <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">
              Upload PDF, DOCX, TXT, MD, or CSV files. Inspect vector chunks and preview extraction.
            </p>
          </div>
          <span className="text-[11px] font-medium text-indigo-400 mt-3 block">
            Manage repository →
          </span>
        </div>

        <div
          onClick={() => navigate('/summarize')}
          className="surface-card surface-hover p-4 cursor-pointer flex flex-col justify-between"
        >
          <div>
            <div className="flex items-center justify-between mb-2">
              <div className="w-8 h-8 rounded-lg bg-sky-950/60 border border-sky-800/40 flex items-center justify-center text-sky-400">
                <FileSearch className="w-4 h-4" />
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-slate-500" />
            </div>
            <h3 className="text-xs font-semibold text-slate-100">Document Summarization</h3>
            <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">
              Extract structured executive summaries, findings, key points, and risks with citations.
            </p>
          </div>
          <span className="text-[11px] font-medium text-sky-400 mt-3 block">
            Generate summary →
          </span>
        </div>

        <div
          onClick={() => navigate('/compare')}
          className="surface-card surface-hover p-4 cursor-pointer flex flex-col justify-between"
        >
          <div>
            <div className="flex items-center justify-between mb-2">
              <div className="w-8 h-8 rounded-lg bg-purple-950/60 border border-purple-800/40 flex items-center justify-center text-purple-400">
                <GitCompare className="w-4 h-4" />
              </div>
              <ArrowRight className="w-3.5 h-3.5 text-slate-500" />
            </div>
            <h3 className="text-xs font-semibold text-slate-100">Cross-Document Comparison</h3>
            <p className="text-[11px] text-slate-400 mt-1 leading-relaxed">
              Compare multiple documents to identify similarities, differences, and factual conflicts.
            </p>
          </div>
          <span className="text-[11px] font-medium text-purple-400 mt-3 block">
            Compare documents →
          </span>
        </div>
      </div>

      {/* Recent Documents Table Preview */}
      <div className="surface-card border-slate-800 overflow-hidden">
        <div className="p-4 border-b border-slate-800 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4 text-slate-400" />
            <h3 className="text-xs font-semibold text-slate-100">
              Recently Ingested Documents
            </h3>
            <span className="text-[11px] font-mono text-slate-500">({documents.length})</span>
          </div>
          <Button
            variant="ghost"
            size="sm"
            onClick={() => navigate('/documents')}
          >
            View All
          </Button>
        </div>

        {documents.length === 0 ? (
          <div className="text-center py-10 px-4 text-xs text-slate-400">
            <p>No documents uploaded yet.</p>
            <p className="text-[11px] text-slate-500 mt-1">Upload a document to start asking questions with grounded citations.</p>
            <Button
              variant="primary"
              size="sm"
              icon={Plus}
              onClick={() => navigate('/documents')}
              className="mt-3"
            >
              Upload First Document
            </Button>
          </div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-slate-300">
              <thead className="text-[11px] font-medium text-slate-400 uppercase tracking-wider bg-slate-950/60 border-b border-slate-800">
                <tr>
                  <th className="py-2.5 px-4">Filename</th>
                  <th className="py-2.5 px-4">Format</th>
                  <th className="py-2.5 px-4">Size</th>
                  <th className="py-2.5 px-4">Chunks</th>
                  <th className="py-2.5 px-4 text-right">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/80">
                {documents.slice(0, 5).map((doc) => (
                  <tr key={doc.document_id} className="hover:bg-slate-850/60 transition-colors">
                    <td className="py-2.5 px-4 font-medium text-slate-200 max-w-xs truncate">
                      {doc.original_filename}
                    </td>
                    <td className="py-2.5 px-4">
                      {getFormatBadge(doc.file_type)}
                    </td>
                    <td className="py-2.5 px-4 text-slate-400 font-mono text-[11px]">
                      {formatSize(doc.file_size_bytes)}
                    </td>
                    <td className="py-2.5 px-4 text-slate-300 font-mono text-[11px]">
                      {doc.chunk_count || 0}
                    </td>
                    <td className="py-2.5 px-4 text-right">
                      <button
                        onClick={() => navigate('/chat', { state: { selectedDocId: doc.document_id } })}
                        className="text-xs text-indigo-400 hover:text-indigo-300 font-medium transition-colors"
                      >
                        Chat →
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
};

export default DashboardPage;
