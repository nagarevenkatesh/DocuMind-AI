import api from './api';

export const summaryService = {
  async summarizeDocument(documentId, options = {}) {
    const params = {};
    if (options.section?.trim()) params.section = options.section.trim();
    if (options.detail) params.detail = options.detail;
    return await api.post(`/documents/${documentId}/summarize`, null, { params });
  },
};

export default summaryService;
