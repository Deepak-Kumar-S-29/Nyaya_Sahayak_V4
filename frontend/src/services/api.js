import axios from 'axios';

// V4: Vite proxies /api -> FastAPI on 127.0.0.1:8000 (see vite.config.js).
const API_BASE = import.meta.env.VITE_API_BASE_URL || '/api';

const api = axios.create({
  baseURL: API_BASE,
  timeout: 180000,
  headers: { 'Content-Type': 'application/json' },
});

// Gemini key lives ONLY in the browser (localStorage), never on the server.
const geminiKey = () => localStorage.getItem('nyaya_gemini_key') || '';

export const legalApi = {
  getHealth: () => api.get('/health').then((r) => r.data),

  // V4 ask — short bullet-point answers; strict "I don't know" guardrail.
  ask: ({ question, language = 'en', aiMode = 'auto' }) =>
    api.post('/ask', { question, language, ai_mode: aiMode, gemini_key: geminiKey() }).then((r) => r.data),

  sendChatMessage: ({ question, language = 'auto', conversationId = null, retrievalMethod = 'hybrid', topK = 5, actFilter = null }) =>
    api.post('/chat', { question, language, conversation_id: conversationId, retrieval_method: retrievalMethod, top_k: topK, act_filter: actFilter || null, gemini_key: geminiKey() }).then((r) => r.data),

  listConversations: () => api.get('/conversations').then((r) => r.data),
  createConversation: (title = 'New Legal Consultation', language = 'en') =>
    api.post('/conversations', { title, language }).then((r) => r.data),
  getConversation: (conversationId) => api.get(`/conversations/${conversationId}`).then((r) => r.data),
  clearConversation: (conversationId) => api.post(`/conversations/${conversationId}/clear`).then((r) => r.data),
  deleteConversation: (conversationId) => api.delete(`/conversations/${conversationId}`).then((r) => r.data),

  retrieveSections: ({ query, method = 'hybrid', topK = 5, actFilter = null, language = 'auto', compareAll = false }) =>
    api.post('/retrieve', { query, method, top_k: topK, act_filter: actFilter || null, language, compare_all: compareAll }).then((r) => r.data),

  listActs: () => api.get('/acts').then((r) => r.data.acts || r.data),
  listActSections: (actId, { search = '', offset = 0, limit = 50 } = {}) =>
    api.get(`/acts/${actId}/sections`, { params: { search: search || undefined, offset, limit } }).then((r) => r.data),
  getSectionById: (sectionId) => api.get(`/section/${encodeURIComponent(sectionId)}`).then((r) => r.data),

  listJudgments: () => api.get('/judgments').then((r) => r.data.judgments || r.data),
  getJudgmentById: (judgmentId) => api.get(`/judgments/${encodeURIComponent(judgmentId)}`).then((r) => r.data),

  summarizeJudgment: ({ judgmentText = null, judgmentId = null, title = null, numSentences = 7, abstractiveModel = 't5', referenceSummary = null }) =>
    api.post('/summarize', { judgment_text: judgmentText || null, judgment_id: judgmentId || null, title: title || null, num_sentences: numSentences, abstractive_model: abstractiveModel, reference_summary: referenceSummary || null }).then((r) => r.data),

  getEvaluationResults: () => api.get('/evaluation/results').then((r) => r.data),
  getLiveEvaluation: () => api.get('/evaluation/live').then((r) => r.data),

  getMethods: (q) => api.get('/methods', { params: { q } }).then((r) => r.data),

  // V3 features, now in V4
  getHistory: () => api.get('/history').then((r) => r.data.history || []),
  deleteHistoryEntry: (id) => api.delete(`/history/${id}`).then((r) => r.data),
  clearHistory: () => api.delete('/history').then((r) => r.data),
  testGeminiKey: (key) => api.post('/test-gemini', { key }).then((r) => r.data),
  uploadJudgment: (formData) => api.post('/upload-judgment', formData, { headers: { 'Content-Type': 'multipart/form-data' } }).then((r) => r.data),
  uploadAct: (formData) => api.post('/upload-act', formData, { headers: { 'Content-Type': 'multipart/form-data' } }).then((r) => r.data),
  getSampleJudgment: (n = 1) => api.get('/sample-judgment', { params: { n } }).then((r) => r.data),
};

export default legalApi;
