import axios from 'axios';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || '/api/v1';

export const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
  timeout: 45000,
});

// Request interceptor: attach JWT access token if available
api.interceptors.request.use(
  (config) => {
    const token = localStorage.getItem('documind_token');
    if (token) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

// Response interceptor: extract envelope data & handle 401 unauthenticated
api.interceptors.response.use(
  (response) => {
    // If backend uses standard envelope { success: true, data: ... }
    if (response.data && response.data.success !== undefined) {
      return response.data.data;
    }
    return response.data;
  },
  (error) => {
    if (error.response) {
      // 401 Unauthorized: token expired or invalid
      if (error.response.status === 401) {
        localStorage.removeItem('documind_token');
        localStorage.removeItem('documind_user');
        if (!window.location.pathname.includes('/login') && !window.location.pathname.includes('/register')) {
          window.location.href = '/login';
        }
      }

      // Extract error message from API standard envelope or detail
      const errData = error.response.data;
      const message =
        errData?.error?.message ||
        errData?.detail ||
        (typeof errData?.error === 'string' ? errData.error : null) ||
        'An error occurred while processing your request.';

      return Promise.reject(new Error(message));
    } else if (error.request) {
      return Promise.reject(new Error('Unable to connect to DocuMind backend server. Please check your network or server status.'));
    }
    return Promise.reject(error);
  }
);

export default api;
