import React, { createContext, useContext, useState, useEffect } from 'react';
import authService from '../services/authService';

const AuthContext = createContext(null);

export const AuthProvider = ({ children }) => {
  const [currentUser, setCurrentUser] = useState(null);
  const [token, setToken] = useState(() => localStorage.getItem('documind_token'));
  const [loading, setLoading] = useState(true);

  // Validate existing token on mount
  useEffect(() => {
    const initializeAuth = async () => {
      const storedToken = localStorage.getItem('documind_token');
      if (storedToken) {
        try {
          const user = await authService.getMe();
          setCurrentUser(user);
          localStorage.setItem('documind_user', JSON.stringify(user));
        } catch (err) {
          console.warn('Session expired or invalid token:', err.message);
          authService.logout();
          setToken(null);
          setCurrentUser(null);
        }
      }
      setLoading(false);
    };

    initializeAuth();
  }, []);

  const login = async (email, password) => {
    const data = await authService.login(email, password);
    setToken(data.access_token);
    try {
      const user = await authService.getMe();
      setCurrentUser(user);
      localStorage.setItem('documind_user', JSON.stringify(user));
      return user;
    } catch (err) {
      console.error('Failed to fetch user details after login:', err);
      throw err;
    }
  };

  const register = async (email, password) => {
    const data = await authService.register(email, password);
    // After registration, automatically log the user in
    return await login(email, password);
  };

  const logout = () => {
    authService.logout();
    setToken(null);
    setCurrentUser(null);
  };

  const value = {
    currentUser,
    token,
    isAuthenticated: !!token && !!currentUser,
    loading,
    login,
    register,
    logout,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
};

export const useAuth = () => {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error('useAuth must be used within an AuthProvider');
  }
  return context;
};

export default AuthContext;
