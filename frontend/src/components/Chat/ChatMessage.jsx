import React, { useState } from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  User,
  Copy,
  Check,
  ShieldCheck,
  AlertTriangle,
  CornerDownRight,
  Sparkles,
  Volume2,
  VolumeX,
  ThumbsUp,
  ThumbsDown,
  Lightbulb,
  ListOrdered,
  FileCheck,
  HelpCircle
} from 'lucide-react';
import SourceCitation from './SourceCitation';
import Badge from '../Common/Badge';

/**
 * Custom Code Block with language header and copy button
 */
const CodeBlock = ({ inline, className, children, ...props }) => {
  const [copied, setCopied] = useState(false);
  const match = /language-(\w+)/.exec(className || '');
  const language = match ? match[1] : '';
  const codeContent = String(children).replace(/\n$/, '');

  if (inline) {
    return (
      <code
        className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-indigo-300 font-mono text-[12px]"
        {...props}
      >
        {children}
      </code>
    );
  }

  const handleCopy = () => {
    navigator.clipboard.writeText(codeContent);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="my-3 rounded-lg border border-slate-800 bg-slate-950 overflow-hidden text-xs">
      <div className="flex items-center justify-between px-3 py-1.5 bg-slate-900/90 border-b border-slate-800 text-[11px] text-slate-400 font-mono">
        <span>{language || 'code'}</span>
        <button
          onClick={handleCopy}
          className="flex items-center gap-1 hover:text-slate-200 transition-colors"
          title="Copy code"
        >
          {copied ? (
            <>
              <Check className="w-3 h-3 text-emerald-400" />
              <span className="text-emerald-400">Copied</span>
            </>
          ) : (
            <>
              <Copy className="w-3 h-3" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>
      <pre className="p-3 overflow-x-auto font-mono text-slate-200 text-xs leading-relaxed">
        <code>{children}</code>
      </pre>
    </div>
  );
};

export const ChatMessage = ({
  message,
  onFollowUpClick,
  isLatestAssistant = false,
}) => {
  const [copied, setCopied] = useState(false);
  const [isSpeaking, setIsSpeaking] = useState(false);
  const [feedback, setFeedback] = useState(null); // 'up' | 'down' | null
  const isUser = message.role === 'user';

  const copyContent = () => {
    navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const toggleSpeech = () => {
    if (!('speechSynthesis' in window)) return;

    if (isSpeaking) {
      window.speechSynthesis.cancel();
      setIsSpeaking(false);
    } else {
      window.speechSynthesis.cancel(); // cancel any ongoing speech
      const utterance = new SpeechSynthesisUtterance(message.content);
      utterance.rate = 1.0;
      utterance.onend = () => setIsSpeaking(false);
      utterance.onerror = () => setIsSpeaking(false);
      window.speechSynthesis.speak(utterance);
      setIsSpeaking(true);
    }
  };

  const handleFeedback = (type) => {
    setFeedback((prev) => (prev === type ? null : type));
  };

  // Predefined quick explanation follow-ups
  const quickFollowUps = [
    {
      label: 'Explain simply',
      icon: Lightbulb,
      query: 'Can you explain this in simpler, non-technical terms?',
    },
    {
      label: 'Key takeaways',
      icon: FileCheck,
      query: 'What are the main key takeaways in bullet points?',
    },
    {
      label: 'Step-by-step breakdown',
      icon: ListOrdered,
      query: 'Can you break this down step-by-step with details?',
    },
    {
      label: 'Give an example',
      icon: HelpCircle,
      query: 'Can you provide a concrete example from the document?',
    },
  ];

  return (
    <div
      className={`flex items-start gap-3 ${
        isUser ? 'flex-row-reverse' : 'flex-row'
      }`}
    >
      {/* Role Avatar */}
      <div
        className={`w-8 h-8 rounded-lg flex items-center justify-center shrink-0 text-xs font-semibold shadow-sm ${
          isUser
            ? 'bg-indigo-600 text-white'
            : 'bg-slate-850 border border-slate-700 text-indigo-400'
        }`}
      >
        {isUser ? (
          <User className="w-4 h-4" />
        ) : (
          <Sparkles className="w-4 h-4 text-indigo-400" />
        )}
      </div>

      {/* Message Bubble Container */}
      <div
        className={`max-w-[88%] sm:max-w-[82%] rounded-xl p-4 relative group ${
          isUser
            ? 'bg-indigo-600 text-white shadow-subtle'
            : 'surface-card text-slate-100 border-slate-800 shadow-sm'
        }`}
      >
        {/* Assistant Header badges & provenance indicators */}
        {!isUser && (
          <div className="flex flex-wrap items-center justify-between gap-2 mb-3 pb-2.5 border-b border-slate-800">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-xs text-slate-200 flex items-center gap-1.5">
                <span>DocuMind AI</span>
              </span>

              {message.grounded !== undefined && (
                <Badge
                  variant={message.grounded ? 'success' : 'warning'}
                  size="sm"
                  className="gap-1"
                >
                  {message.grounded ? (
                    <>
                      <ShieldCheck className="w-3 h-3" /> Citation checks passed
                    </>
                  ) : (
                    <>
                      <AlertTriangle className="w-3 h-3" /> Unverified
                    </>
                  )}
                </Badge>
              )}

              {message.is_fallback && (
                <Badge variant="warning" size="sm">
                  {message.generation_mode === 'extractive_fallback' ? 'Extractive fallback' : 'Limited answer'}
                </Badge>
              )}
            </div>

            {/* Quick action buttons */}
            <div className="flex items-center gap-1">
              {'speechSynthesis' in window && (
                <button
                  onClick={toggleSpeech}
                  className={`p-1.5 rounded transition-colors ${
                    isSpeaking
                      ? 'text-indigo-400 bg-indigo-950/50'
                      : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800'
                  }`}
                  title={isSpeaking ? 'Stop listening' : 'Listen to answer'}
                  aria-label="Read aloud"
                >
                  {isSpeaking ? (
                    <VolumeX className="w-3.5 h-3.5" />
                  ) : (
                    <Volume2 className="w-3.5 h-3.5" />
                  )}
                </button>
              )}

              <button
                onClick={copyContent}
                className="p-1.5 rounded text-slate-400 hover:text-slate-200 hover:bg-slate-800 transition-colors"
                title="Copy answer"
                aria-label="Copy answer"
              >
                {copied ? (
                  <Check className="w-3.5 h-3.5 text-emerald-400" />
                ) : (
                  <Copy className="w-3.5 h-3.5" />
                )}
              </button>
            </div>
          </div>
        )}

        {!isUser && message.generation_message && (
          <div role="status" className="mb-3 rounded-md border border-amber-800/50 bg-amber-950/30 px-3 py-2 text-xs text-amber-200">
            {message.generation_message}
          </div>
        )}

        {/* Resolved Query indicator for multi-turn conversational follow-ups */}
        {!isUser && message.resolved_query && (
          <div className="mb-3 p-2 rounded-lg bg-slate-950/90 border border-slate-800 text-[11px] text-slate-300 flex items-center gap-1.5">
            <CornerDownRight className="w-3.5 h-3.5 shrink-0 text-indigo-400" />
            <span className="text-slate-400">Context Resolved:</span>
            <span className="text-slate-200 font-medium truncate">
              "{message.resolved_query}"
            </span>
          </div>
        )}

        {/* Body Content with Markdown formatting */}
        {isUser ? (
          <div className="leading-relaxed whitespace-pre-wrap font-sans text-sm break-words">
            {message.content}
          </div>
        ) : (
          <div className="prose prose-invert max-w-none text-slate-100 text-sm leading-relaxed">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                h1: ({ children }) => (
                  <h1 className="text-base sm:text-lg font-bold text-slate-100 mt-3 mb-2 pb-1 border-b border-slate-800">
                    {children}
                  </h1>
                ),
                h2: ({ children }) => (
                  <h2 className="text-sm sm:text-base font-semibold text-indigo-300 mt-3 mb-1.5">
                    {children}
                  </h2>
                ),
                h3: ({ children }) => (
                  <h3 className="text-xs sm:text-sm font-semibold text-slate-200 mt-2 mb-1">
                    {children}
                  </h3>
                ),
                p: ({ children }) => (
                  <p className="mb-2.5 last:mb-0 leading-relaxed text-slate-200 text-sm">
                    {children}
                  </p>
                ),
                ul: ({ children }) => (
                  <ul className="my-2 space-y-1.5 pl-5 list-disc marker:text-indigo-400 text-slate-200 text-sm">
                    {children}
                  </ul>
                ),
                ol: ({ children }) => (
                  <ol className="my-2 space-y-1.5 pl-5 list-decimal marker:text-indigo-400 text-slate-200 text-sm">
                    {children}
                  </ol>
                ),
                li: ({ children }) => (
                  <li className="leading-relaxed">{children}</li>
                ),
                strong: ({ children }) => (
                  <strong className="font-semibold text-white">
                    {children}
                  </strong>
                ),
                em: ({ children }) => (
                  <em className="italic text-slate-300">{children}</em>
                ),
                blockquote: ({ children }) => (
                  <blockquote className="border-l-2 border-indigo-500 bg-indigo-950/20 pl-3 py-1.5 my-2 text-slate-300 italic text-xs sm:text-sm rounded-r">
                    {children}
                  </blockquote>
                ),
                table: ({ children }) => (
                  <div className="overflow-x-auto my-3 rounded-lg border border-slate-800">
                    <table className="min-w-full divide-y divide-slate-800 text-left text-xs">
                      {children}
                    </table>
                  </div>
                ),
                thead: ({ children }) => (
                  <thead className="bg-slate-900 text-slate-200 font-semibold">
                    {children}
                  </thead>
                ),
                tbody: ({ children }) => (
                  <tbody className="divide-y divide-slate-800/60 bg-slate-950/50 text-slate-300">
                    {children}
                  </tbody>
                ),
                th: ({ children }) => (
                  <th className="px-3 py-2 text-xs font-semibold text-slate-300">
                    {children}
                  </th>
                ),
                td: ({ children }) => (
                  <td className="px-3 py-2 text-xs text-slate-300">
                    {children}
                  </td>
                ),
                code: CodeBlock,
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>
        )}

        {/* Citations section */}
        {!isUser && message.sources && message.sources.length > 0 && (
          <SourceCitation sources={message.sources} />
        )}

        {/* Message Footer: Feedback and Quick Explain Prompts */}
        {!isUser && (
          <div className="mt-3 pt-2 flex flex-wrap items-center justify-between gap-2 border-t border-slate-800/60 text-[11px] text-slate-400">
            {/* Helpful Feedback */}
            <div className="flex items-center gap-1.5">
              <span className="text-[11px] text-slate-500">Was this clear?</span>
              <button
                onClick={() => handleFeedback('up')}
                className={`p-1 rounded transition-colors ${
                  feedback === 'up'
                    ? 'text-emerald-400 bg-emerald-950/50'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-850'
                }`}
                title="Helpful and clear"
              >
                <ThumbsUp className="w-3 h-3" />
              </button>
              <button
                onClick={() => handleFeedback('down')}
                className={`p-1 rounded transition-colors ${
                  feedback === 'down'
                    ? 'text-rose-400 bg-rose-950/50'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-850'
                }`}
                title="Needs more clarity"
              >
                <ThumbsDown className="w-3 h-3" />
              </button>
              {feedback && (
                <span className="text-[10px] text-slate-400 italic ml-1">
                  Thanks for your feedback!
                </span>
              )}
            </div>

            {/* Quick Follow-up chips for the latest AI message */}
            {isLatestAssistant && onFollowUpClick && (
              <div className="w-full mt-2 pt-2 border-t border-slate-800/40">
                <div className="text-[11px] font-medium text-slate-400 mb-1.5 flex items-center gap-1">
                  <Sparkles className="w-3 h-3 text-indigo-400" />
                  <span>Explain further:</span>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {quickFollowUps.map((item, idx) => {
                    const Icon = item.icon;
                    return (
                      <button
                        key={idx}
                        onClick={() => onFollowUpClick(item.query)}
                        className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-slate-950 hover:bg-slate-850 border border-slate-800 hover:border-slate-700 text-slate-300 text-[11px] transition-all hover:text-white"
                      >
                        <Icon className="w-3 h-3 text-indigo-400" />
                        <span>{item.label}</span>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default ChatMessage;
