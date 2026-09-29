import api from './api';

export const conversationService = {
  async createConversation(title = 'New Conversation') {
    return await api.post('/conversations', { title });
  },

  async listConversations() {
    return await api.get('/conversations');
  },

  async getConversation(conversationId) {
    return await api.get(`/conversations/${conversationId}`);
  },

  async getMessages(conversationId) {
    return await api.get(`/conversations/${conversationId}/messages`);
  },

  async deleteConversation(conversationId) {
    return await api.delete(`/conversations/${conversationId}`);
  },
};

export default conversationService;
