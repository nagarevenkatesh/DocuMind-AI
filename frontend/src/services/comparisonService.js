import api from './api';

export const comparisonService = {
  async compareDocuments(documentIds) {
    return await api.post('/documents/compare', { document_ids: documentIds });
  },
};

export default comparisonService;
