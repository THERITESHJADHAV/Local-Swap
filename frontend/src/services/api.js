import axios from 'axios';

const API_BASE = '/api';

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

// ===== Users =====
export const getUsers = (params) => api.get('/users/', { params });
export const getUser = (id) => api.get(`/users/${id}/`);
export const getCurrentUser = () => api.get('/users/me/');
export const updateCurrentUser = (data) => api.patch('/users/me/', data);

// ===== Categories =====
export const getCategories = () => api.get('/categories/');

// ===== Exchanges =====
export const getExchanges = (params) => api.get('/exchanges/', { params });
export const getExchange = (id) => api.get(`/exchanges/${id}/`);
export const createExchange = (data) => api.post('/exchanges/', data);
export const updateExchange = (id, data) => api.patch(`/exchanges/${id}/`, data);

// ===== Conversations & Messages =====
export const getConversations = () => api.get('/conversations/');
export const getMessages = (conversationId) =>
  api.get(`/conversations/${conversationId}/messages/`);
export const sendMessage = (conversationId, data) =>
  api.post(`/conversations/${conversationId}/messages/`, data);

// ===== Skill Loops =====
export const getSkillLoops = () => api.get('/skillloops/');
export const getLoopStats = () => api.get('/skillloops/stats/');

// ===== Community =====
export const getCommunityPosts = (params) => api.get('/community/posts/', { params });
export const createCommunityPost = (data) => api.post('/community/posts/', data);
export const getCommunityEvents = () => api.get('/community/events/');
export const getTopContributors = () => api.get('/community/contributors/');
export const uploadCommunityImage = (file) => {
  const formData = new FormData();
  formData.append('image', file);
  return api.post('/community/upload/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};


export default api;
