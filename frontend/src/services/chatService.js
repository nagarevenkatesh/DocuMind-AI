import api from './api';

export const chatService = {
  async sendQuery({ query, conversationId = null, documentId = null, topK = null }) {
    const payload = { query };
    if (conversationId) payload.conversation_id = conversationId;
    if (documentId) payload.document_id = documentId;
    if (topK) payload.top_k = topK;

    return await api.post('/chat/query', payload);
  },
};

export default chatService;
