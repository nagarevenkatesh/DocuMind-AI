import api from './api';

export const documentService = {
  async uploadDocument(file, chunkSize = null, chunkOverlap = null, onUploadProgress = null) {
    const formData = new FormData();
    formData.append('file', file);

    const params = {};
    if (chunkSize) params.chunk_size = chunkSize;
    if (chunkOverlap) params.chunk_overlap = chunkOverlap;

    return await api.post('/documents/upload', formData, {
      headers: {
        'Content-Type': 'multipart/form-data',
      },
      params,
      onUploadProgress: onUploadProgress ? (event) => onUploadProgress(event.loaded, event.total) : undefined,
    });
  },

  async listDocuments() {
    return await api.get('/documents');
  },

  async getDocument(documentId) {
    return await api.get(`/documents/${documentId}`);
  },

  async getDocumentVersions(documentId) {
    return await api.get(`/documents/${documentId}/versions`);
  },

  async deleteDocument(documentId) {
    return await api.delete(`/documents/${documentId}`);
  },

  async retryDocument(documentId) {
    return await api.post(`/documents/${documentId}/retry`);
  },
};

export default documentService;
