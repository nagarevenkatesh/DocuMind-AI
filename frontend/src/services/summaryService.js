import api from './api';

export const summaryService = {
  async summarizeDocument(documentId) {
    return await api.post(`/documents/${documentId}/summarize`);
  },
};

export default summaryService;
