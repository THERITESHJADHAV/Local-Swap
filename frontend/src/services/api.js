import axios from 'axios';

const API_BASE = import.meta.env.VITE_API_BASE || '/api';

const api = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
});

api.interceptors.request.use((config) => {
  const token = localStorage.getItem('localswap_token');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

api.interceptors.response.use(
  (response) => response,
  (error) => {
    if (error.response?.status === 401) {
      const url = error.config?.url || '';
      if (!url.includes('/auth/login') && !url.includes('/auth/register')) {
        localStorage.removeItem('localswap_token');
        window.dispatchEvent(new CustomEvent('localswap:unauthorized'));
      }
    }
    return Promise.reject(error);
  }
);

// ===== Auth =====
export const loginUser = (data) => api.post('/auth/login/', data);
export const registerUser = (data) => api.post('/auth/register/', data);
export const logoutUser = () => api.post('/auth/logout/');

// ===== Users =====
export const getUsers = (params) => api.get('/users/', { params });
export const getUser = (id) => api.get(`/users/${id}/`);
export const getCurrentUser = () => api.get('/users/me/');
export const updateCurrentUser = (data) => api.patch('/users/me/', data);
export const toggleUserBookmark = (id) => api.post(`/users/${id}/bookmark/`);

// ===== Notifications =====
export const getNotifications = () => api.get('/notifications/');
export const markNotificationRead = (id) => api.patch(`/notifications/${id}/read/`);
export const markAllNotificationsRead = () => api.post('/notifications/read-all/');

// ===== Categories =====
export const getCategories = () => api.get('/categories/');

// ===== Exchanges =====
export const getExchanges = (params) => api.get('/exchanges/', { params });
export const getExchange = (id) => api.get(`/exchanges/${id}/`);
export const createExchange = (data) => api.post('/exchanges/', data);
export const updateExchange = (id, data) => api.patch(`/exchanges/${id}/`, data);
export const submitExchangeReview = (id, data) => api.post(`/exchanges/${id}/review/`, data);

// ===== Conversations & Messages =====
export const getConversations = () => api.get('/conversations/');
export const createConversation = (data) => api.post('/conversations/', data);
export const getMessages = (conversationId) =>
  api.get(`/conversations/${conversationId}/messages/`);
export const sendMessage = (conversationId, data) =>
  api.post(`/conversations/${conversationId}/messages/`, data);
export const deleteMessage = (conversationId, msgId) =>
  api.delete(`/conversations/${conversationId}/messages/${msgId}/`);

// ===== Skill Loops =====
export const getSkillLoops = (params) => api.get('/skillloops/', { params });
export const discoverSkillLoops = (cycleLengths) =>
  api.post('/skillloops/discover/', cycleLengths ? { cycle_lengths: cycleLengths } : {});
export const getSkillLoopCandidate = (loopId) => api.get(`/skillloops/candidates/${loopId}/`);
export const getSkillLoopProposals = (params) => api.get('/skillloops/proposals/', { params });
export const getSkillLoopProposal = (proposalId) => api.get(`/skillloops/proposals/${proposalId}/`);
export const acceptSkillLoopProposal = (proposalId) =>
  api.post(`/skillloops/proposals/${proposalId}/accept/`);
export const rejectSkillLoopProposal = (proposalId) =>
  api.post(`/skillloops/proposals/${proposalId}/reject/`);
export const getSkillLoopExchanges = (params) =>
  api.get('/skillloops/exchanges/', { params });
export const getSkillLoopExchange = (exchangeId) =>
  api.get(`/skillloops/exchanges/${exchangeId}/`);
export const startSkillLoopExchange = (exchangeId) =>
  api.post(`/skillloops/exchanges/${exchangeId}/start/`);
export const completeSkillLoopExchange = (exchangeId) =>
  api.post(`/skillloops/exchanges/${exchangeId}/complete/`);
export const confirmSkillLoopExchange = (exchangeId) =>
  api.post(`/skillloops/exchanges/${exchangeId}/confirm/`);
export const disputeSkillLoopExchange = (exchangeId, data) =>
  api.post(`/skillloops/exchanges/${exchangeId}/dispute/`, data);
export const cancelSkillLoopExchange = (exchangeId) =>
  api.post(`/skillloops/exchanges/${exchangeId}/cancel/`);
export const getLoopStats = () => api.get('/skillloops/stats/');
export const getSkillLoopProfile = () => api.get('/skillloops/profile/');
export const initSkillLoopProfile = (data = {}) => api.post('/skillloops/profile/', data);
export const updateSkillLoopProfile = (data) => api.patch('/skillloops/profile/', data);
export const updateSkillLoopTeachSkills = (teach_skills) =>
  api.put('/skillloops/profile/teach-skills/', { teach_skills });
export const updateSkillLoopLearnSkills = (learn_skills) =>
  api.put('/skillloops/profile/learn-skills/', { learn_skills });
export const updateSkillLoopAvailability = (data) =>
  api.put('/skillloops/profile/availability/', data);
export const updateSkillLoopStatus = (status) =>
  api.patch('/skillloops/profile/status/', { status });

// ===== Community =====
export const getCommunityPosts = (params) => api.get('/community/posts/', { params });
export const createCommunityPost = (data) => api.post('/community/posts/', data);
export const updateCommunityPost = (id, data) => api.patch(`/community/posts/${id}/`, data);
export const deleteCommunityPost = (id) => api.delete(`/community/posts/${id}/`);
export const togglePostLike = (id) => api.post(`/community/posts/${id}/like/`);
export const getPostComments = (id) => api.get(`/community/posts/${id}/comments/`);
export const addPostComment = (id, data) => api.post(`/community/posts/${id}/comments/`, data);
export const deletePostComment = (commentId) => api.delete(`/community/comments/${commentId}/`);
export const getCommunityEvents = () => api.get('/community/events/');
export const toggleEventRsvp = (id) => api.post(`/community/events/${id}/rsvp/`);
export const getTopContributors = () => api.get('/community/contributors/');
export const uploadCommunityImage = (file) => {
  const formData = new FormData();
  formData.append('image', file);
  return api.post('/community/upload/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
};

export default api;
