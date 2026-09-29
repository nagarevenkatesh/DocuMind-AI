import api from './api';

export const authService = {
  async register(email, password) {
    return await api.post('/auth/register', { email, password });
  },

  async login(email, password) {
    const data = await api.post('/auth/login', { email, password });
    if (data.access_token) {
      localStorage.setItem('documind_token', data.access_token);
    }
    return data;
  },

  async getMe() {
    return await api.get('/auth/me');
  },

  logout() {
    localStorage.removeItem('documind_token');
    localStorage.removeItem('documind_user');
  },
};

export default authService;
