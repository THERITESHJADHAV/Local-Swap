import { createContext, useContext, useState, useEffect, useCallback } from 'react';
import { getCurrentUser, loginUser, registerUser, logoutUser } from '../services/api';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [currentUser, setCurrentUser] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  const refreshUser = useCallback(async () => {
    const token = localStorage.getItem('localswap_token');
    if (!token) {
      setCurrentUser(null);
      setAuthLoading(false);
      return null;
    }
    try {
      const res = await getCurrentUser();
      setCurrentUser(res.data);
      return res.data;
    } catch {
      localStorage.removeItem('localswap_token');
      setCurrentUser(null);
      return null;
    } finally {
      setAuthLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshUser();
    const handleUnauthorized = () => {
      setCurrentUser(null);
    };
    window.addEventListener('localswap:unauthorized', handleUnauthorized);
    return () => window.removeEventListener('localswap:unauthorized', handleUnauthorized);
  }, [refreshUser]);

  const login = async (credentials) => {
    const res = await loginUser(credentials);
    localStorage.setItem('localswap_token', res.data.token);
    setCurrentUser(res.data.user);
    return res.data.user;
  };

  const register = async (payload) => {
    const res = await registerUser(payload);
    localStorage.setItem('localswap_token', res.data.token);
    setCurrentUser(res.data.user);
    return res.data.user;
  };

  const logout = async () => {
    try {
      await logoutUser();
    } catch {
      // ignore network error on logout
    } finally {
      localStorage.removeItem('localswap_token');
      setCurrentUser(null);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        currentUser,
        setCurrentUser,
        authLoading,
        login,
        register,
        logout,
        refreshUser,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
