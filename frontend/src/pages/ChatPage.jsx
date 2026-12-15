import React, { useState, useEffect } from 'react';
import { useLocation } from 'react-router-dom';
import ConversationList from '../components/Chat/ConversationList';
import ChatWindow from '../components/Chat/ChatWindow';
import conversationService from '../services/conversationService';
import documentService from '../services/documentService';
import chatService from '../services/chatService';

export const ChatPage = () => {
  const location = useLocation();

  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [documents, setDocuments] = useState([]);
  const [selectedDocId, setSelectedDocId] = useState(
    location.state?.selectedDocId || null
  );
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState(null);
  const [mobileConversationsOpen, setMobileConversationsOpen] = useState(false);

  // Fetch conversations and documents on mount
  useEffect(() => {
    let isMounted = true;
    const fetchInitialData = async () => {
      try {
        const [convsRes, docsRes] = await Promise.allSettled([
          conversationService.listConversations(),
          documentService.listDocuments(),
        ]);

        if (isMounted) {
          if (convsRes.status === 'fulfilled') {
            const rawConvs = convsRes.value;
            const convList = Array.isArray(rawConvs)
              ? rawConvs
              : Array.isArray(rawConvs?.conversations)
              ? rawConvs.conversations
              : [];
            setConversations(convList);
            if (convList.length > 0) {
              setActiveConversationId(convList[0].conversation_id);
            }
          }
          if (docsRes.status === 'fulfilled') {
            const rawDocs = docsRes.value;
            const docList = Array.isArray(rawDocs)
              ? rawDocs
              : Array.isArray(rawDocs?.items)
              ? rawDocs.items
              : [];
            setDocuments(docList);
          }
        }
      } catch (err) {
        console.error('Failed to load chat initial data:', err);
      }
    };

    fetchInitialData();
    return () => {
      isMounted = false;
    };
  }, []);

  // Fetch messages when active conversation changes
  useEffect(() => {
    if (!activeConversationId) {
      setMessages([]);
      return;
    }

    let isMounted = true;
    const loadConversationMessages = async () => {
      try {
        const data = await conversationService.getConversation(activeConversationId);
        if (isMounted && data?.messages) {
          setMessages(
            data.messages.map((m) => ({
              role: m.role,
              content: m.content,
              sources: m.sources,
              grounded: m.metadata?.grounded,
              is_fallback: m.metadata?.is_fallback,
              generation_mode: m.metadata?.generation_mode,
              generation_message: m.metadata?.generation_message,
              citation_valid: m.metadata?.citation_valid,
            }))
          );
        }
      } catch (err) {
        console.error('Error fetching conversation messages:', err);
      }
    };

    loadConversationMessages();
    return () => {
      isMounted = false;
    };
  }, [activeConversationId]);

  const handleNewConversation = async () => {
    try {
      const newConv = await conversationService.createConversation('New Chat');
      setConversations((prev) => [newConv, ...prev]);
      setActiveConversationId(newConv.conversation_id);
      setMessages([]);
      setMobileConversationsOpen(false);
    } catch (err) {
      console.error('Failed to create new conversation:', err);
    }
  };

  const handleDeleteConversation = async (convId) => {
    try {
      await conversationService.deleteConversation(convId);
      setConversations((prev) => prev.filter((c) => c.conversation_id !== convId));
      if (activeConversationId === convId) {
        const remaining = conversations.filter((c) => c.conversation_id !== convId);
        setActiveConversationId(remaining.length > 0 ? remaining[0].conversation_id : null);
      }
    } catch (err) {
      console.error('Failed to delete conversation:', err);
    }
  };

  const handleSendMessage = async (query) => {
    setIsLoading(true);
    setError(null);

    // Optimistically add user query to messages
    const userMsg = { role: 'user', content: query };
    setMessages((prev) => [...prev, userMsg]);

    try {
      const response = await chatService.sendQuery({
        query,
        conversationId: activeConversationId,
        documentId: selectedDocId,
      });

      const assistantMsg = {
        role: 'assistant',
        content: response.answer,
        sources: response.sources || [],
        grounded: response.grounded,
        resolved_query: response.resolved_query,
        is_fallback: response.is_fallback,
        generation_mode: response.generation_mode,
        generation_message: response.generation_message,
      };

      setMessages((prev) => [...prev, assistantMsg]);

      // If this was the first message in conversation, update title
      if (activeConversationId) {
        setConversations((prev) =>
          prev.map((c) =>
            c.conversation_id === activeConversationId && c.title === 'New Chat'
              ? { ...c, title: query.slice(0, 30) + (query.length > 30 ? '...' : '') }
              : c
          )
        );
      }
    } catch (err) {
      setError(err.message || 'Failed to generate answer. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="h-[calc(100vh-6.5rem)] flex flex-col md:flex-row gap-3.5 relative">
      {/* Mobile Conversation Sidebar Modal / Drawer */}
      {mobileConversationsOpen && (
        <div className="fixed inset-0 z-50 bg-slate-950/80 md:hidden flex">
          <div className="w-72 max-w-[80vw] h-full surface-card border-r border-slate-800 flex flex-col">
            <div className="p-3 border-b border-slate-800 flex items-center justify-between">
              <span className="text-xs font-semibold text-slate-200">Conversations</span>
              <button
                onClick={() => setMobileConversationsOpen(false)}
                className="text-xs text-slate-400 hover:text-slate-200 p-1"
              >
                Close
              </button>
            </div>
            <div className="flex-1 overflow-hidden">
              <ConversationList
                conversations={conversations}
                activeConversationId={activeConversationId}
                onSelectConversation={(id) => {
                  setActiveConversationId(id);
                  setMobileConversationsOpen(false);
                }}
                onNewConversation={handleNewConversation}
                onDeleteConversation={handleDeleteConversation}
              />
            </div>
          </div>
          <div
            className="flex-1"
            onClick={() => setMobileConversationsOpen(false)}
          />
        </div>
      )}

      {/* Desktop Left Column: Conversation Sidebar */}
      <div className="w-60 surface-card border-slate-800 shrink-0 hidden md:flex flex-col overflow-hidden">
        <ConversationList
          conversations={conversations}
          activeConversationId={activeConversationId}
          onSelectConversation={(id) => setActiveConversationId(id)}
          onNewConversation={handleNewConversation}
          onDeleteConversation={handleDeleteConversation}
        />
      </div>

      {/* Right Column: Chat Window */}
      <div className="flex-1 min-w-0 h-full">
        <ChatWindow
          messages={messages}
          isLoading={isLoading}
          error={error}
          onSendMessage={handleSendMessage}
          documents={documents}
          selectedDocumentId={selectedDocId}
          onSelectDocument={(id) => setSelectedDocId(id)}
          onToggleMobileConversations={() => setMobileConversationsOpen(true)}
        />
      </div>
    </div>
  );
};

export default ChatPage;
