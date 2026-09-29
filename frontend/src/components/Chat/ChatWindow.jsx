import React, { useState, useRef, useEffect } from 'react';
import {
  Send,
  AlertCircle,
  FileText,
  Menu,
  Sparkles,
  Filter,
  FileCheck,
  Lightbulb,
  ShieldCheck,
  BarChart3,
  X
} from 'lucide-react';
import ChatMessage from './ChatMessage';
import LoadingSpinner from '../Common/LoadingSpinner';
import Button from '../Common/Button';
import Badge from '../Common/Badge';

export const ChatWindow = ({
  messages = [],
  isLoading = false,
  error = null,
  onSendMessage,
  documents = [],
  selectedDocumentId,
  onSelectDocument,
  onToggleMobileConversations,
}) => {
  const [inputQuery, setInputQuery] = useState('');
  const messagesEndRef = useRef(null);
  const inputRef = useRef(null);

  const safeDocs = Array.isArray(documents)
    ? documents
    : Array.isArray(documents?.items)
    ? documents.items
    : [];

  const selectedDoc = safeDocs.find((d) => d.document_id === selectedDocumentId);

  // Find index of the most recent assistant message
  let lastAssistantIndex = -1;
  for (let i = messages.length - 1; i >= 0; i--) {
    if (messages[i].role === 'assistant') {
      lastAssistantIndex = i;
      break;
    }
  }

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, isLoading]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!inputQuery.trim() || isLoading) return;
    onSendMessage(inputQuery.trim());
    setInputQuery('');
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      handleSubmit(e);
    }
  };

  const starterCategories = [
    {
      title: 'Summarize & Key Points',
      icon: FileCheck,
      color: 'text-indigo-400',
      query: 'What are the main key findings and takeaways in these documents?',
    },
    {
      title: 'Explain Concepts Simply',
      icon: Lightbulb,
      color: 'text-amber-400',
      query: 'Explain the core terminology and concepts in simple terms.',
    },
    {
      title: 'Identify Risks & Limitations',
      icon: ShieldCheck,
      color: 'text-emerald-400',
      query: 'What risks, limitations, or prerequisites are outlined?',
    },
    {
      title: 'Extract Data & Metrics',
      icon: BarChart3,
      color: 'text-sky-400',
      query: 'Extract key quantitative metrics, dates, and specifications.',
    },
  ];

  return (
    <div className="flex flex-col h-full surface-card border-slate-800 overflow-hidden">
      {/* Header bar: Retrieval Scope Selector & Mobile History Button */}
      <div className="p-2.5 px-4 bg-slate-900 border-b border-slate-800 flex items-center justify-between gap-3 text-xs">
        <div className="flex items-center gap-2">
          {onToggleMobileConversations && (
            <button
              onClick={onToggleMobileConversations}
              className="p-1.5 rounded-md text-slate-400 hover:text-slate-200 hover:bg-slate-800 md:hidden transition-colors"
              title="Toggle Conversations"
              aria-label="Toggle Conversations"
            >
              <Menu className="w-4 h-4" />
            </button>
          )}
          <div className="flex items-center gap-1.5 text-slate-300 font-medium">
            <Filter className="w-3.5 h-3.5 text-indigo-400" />
            <span>Search Scope:</span>
          </div>

          {selectedDoc && (
            <Badge variant="primary" size="sm" className="gap-1 hidden sm:inline-flex items-center">
              <span className="truncate max-w-[140px]">{selectedDoc.original_filename}</span>
              <button
                onClick={() => onSelectDocument(null)}
                className="hover:text-white"
                title="Clear filter"
              >
                <X className="w-3 h-3" />
              </button>
            </Badge>
          )}
        </div>

        <div className="flex items-center gap-2">
          <select
            value={selectedDocumentId || ''}
            onChange={(e) => onSelectDocument(e.target.value || null)}
            className="bg-slate-950 border border-slate-800 rounded-md px-2.5 py-1 text-xs text-slate-200 focus:outline-none focus:border-indigo-500 max-w-[200px] sm:max-w-xs truncate font-medium"
          >
            <option value="">All Uploaded Documents ({safeDocs.length})</option>
            {safeDocs.map((doc) => (
              <option key={doc.document_id} value={doc.document_id}>
                {doc.original_filename}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Message List Stream */}
      <div className="flex-1 overflow-y-auto p-4 md:p-5 space-y-4">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center p-4 text-slate-400">
            <div className="w-12 h-12 rounded-xl bg-indigo-950/40 border border-indigo-800/40 flex items-center justify-center text-indigo-400 mb-3 shadow-inner">
              <Sparkles className="w-6 h-6" />
            </div>

            <h3 className="text-sm font-semibold text-slate-100">
              Clear, Grounded AI Explanations
            </h3>

            <p className="text-xs text-slate-400 max-w-md mt-1.5 mb-6 leading-relaxed">
              Ask questions about your uploaded documents. Answers are strictly verified against source passages with exact page numbers and quotes.
            </p>

            {/* Categorized Starter Suggestion Cards */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5 max-w-xl w-full text-left">
              {starterCategories.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <button
                    key={idx}
                    onClick={() => {
                      setInputQuery(item.query);
                      inputRef.current?.focus();
                    }}
                    className="p-3 rounded-xl bg-slate-950/90 hover:bg-slate-850 border border-slate-800 hover:border-slate-700 transition-all group flex flex-col gap-1 text-left"
                  >
                    <div className="flex items-center gap-2">
                      <Icon className={`w-3.5 h-3.5 ${item.color} group-hover:scale-110 transition-transform`} />
                      <span className="text-xs font-semibold text-slate-200">
                        {item.title}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-400 leading-relaxed group-hover:text-slate-300">
                      "{item.query}"
                    </p>
                  </button>
                );
              })}
            </div>
          </div>
        ) : (
          messages.map((msg, idx) => (
            <ChatMessage
              key={idx}
              message={msg}
              onFollowUpClick={(query) => onSendMessage(query)}
              isLatestAssistant={idx === lastAssistantIndex}
            />
          ))
        )}

        {/* Loading generation state */}
        {isLoading && (
          <div className="flex items-start gap-3">
            <div className="w-8 h-8 rounded-lg bg-slate-850 border border-slate-700 flex items-center justify-center text-indigo-400 shrink-0">
              <Sparkles className="w-4 h-4 animate-spin text-indigo-400" />
            </div>
            <div className="surface-card rounded-xl p-3.5 text-xs text-slate-300 border-slate-800 flex items-center gap-3">
              <LoadingSpinner size="sm" />
              <div className="space-y-0.5">
                <p className="font-medium text-slate-200">DocuMind AI is synthesizing your answer...</p>
                <p className="text-[11px] text-slate-400">Retrieving passages and formulating a clear, structured explanation.</p>
              </div>
            </div>
          </div>
        )}

        {/* Error notification */}
        {error && (
          <div className="p-3.5 rounded-xl bg-rose-950/40 border border-rose-900/50 text-rose-300 text-xs flex items-center gap-2.5">
            <AlertCircle className="w-4 h-4 text-rose-400 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Input query bar */}
      <div className="p-3.5 bg-slate-900 border-t border-slate-800">
        <form onSubmit={handleSubmit} className="flex items-center gap-2">
          <textarea
            ref={inputRef}
            rows="1"
            value={inputQuery}
            onChange={(e) => setInputQuery(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask anything or request an explanation... (Press Enter to send, Shift+Enter for new line)"
            className="flex-1 resize-none rounded-lg bg-slate-950 border border-slate-800 px-3.5 py-2.5 text-xs sm:text-sm text-slate-100 placeholder-slate-500 focus:outline-none focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500/30 transition-colors max-h-28"
          />
          <Button
            type="submit"
            variant="primary"
            size="md"
            icon={Send}
            disabled={!inputQuery.trim() || isLoading}
            isLoading={isLoading}
            className="px-4 py-2.5 shrink-0"
          >
            <span>Send</span>
          </Button>
        </form>
      </div>
    </div>
  );
};

export default ChatWindow;
