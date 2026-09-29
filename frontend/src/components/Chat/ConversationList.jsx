import React from 'react';
import { Plus, MessageSquare, Trash2 } from 'lucide-react';
import Button from '../Common/Button';

export const ConversationList = ({
  conversations = [],
  activeConversationId,
  onSelectConversation,
  onNewConversation,
  onDeleteConversation,
}) => {
  // Defensive normalization of conversation data
  const conversationList = Array.isArray(conversations)
    ? conversations
    : Array.isArray(conversations?.conversations)
    ? conversations.conversations
    : [];

  return (
    <div className="flex flex-col h-full bg-slate-900">
      {/* Header & New Conversation Action */}
      <div className="p-3 border-b border-slate-800">
        <Button
          variant="primary"
          size="sm"
          icon={Plus}
          onClick={onNewConversation}
          className="w-full justify-center text-xs"
        >
          New Conversation
        </Button>
      </div>

      {/* Conversation Sessions List */}
      <div className="flex-1 overflow-y-auto p-2 space-y-1">
        {conversationList.length === 0 ? (
          <div className="text-center py-8 px-3 text-xs text-slate-400">
            <p>No conversation history.</p>
            <p className="text-[11px] text-slate-400 mt-1">Start a new chat to query your documents.</p>
          </div>
        ) : (
          conversationList.map((conv) => {
            const isActive = conv.conversation_id === activeConversationId;

            return (
              <div
                key={conv.conversation_id}
                className={`group flex items-center justify-between p-2 rounded-lg cursor-pointer transition-colors ${
                  isActive
                    ? 'bg-indigo-600/15 text-indigo-300 border border-indigo-500/30'
                    : 'text-slate-400 hover:text-slate-200 hover:bg-slate-850'
                }`}
                onClick={() => onSelectConversation(conv.conversation_id)}
              >
                <div className="flex items-center gap-2 min-w-0 pr-1">
                  <MessageSquare className="w-3.5 h-3.5 shrink-0 text-slate-500 group-hover:text-slate-300" />
                  <span className="text-xs font-medium truncate">
                    {conv.title || 'Untitled Chat'}
                  </span>
                </div>

                <button
                  type="button"
                  onClick={(e) => {
                    e.stopPropagation();
                    onDeleteConversation(conv.conversation_id);
                  }}
                  className="opacity-0 group-hover:opacity-100 p-1 rounded hover:text-rose-400 hover:bg-slate-800 transition-opacity"
                  title="Delete Conversation"
                  aria-label="Delete Conversation"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                </button>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
};

export default ConversationList;