import { useState, useEffect, useCallback } from 'react';
import legalApi from '../services/api';

export function useChat() {
  const [conversations, setConversations] = useState([]);
  const [activeConversationId, setActiveConversationId] = useState(null);
  const [messages, setMessages] = useState([]);
  const [language, setLanguage] = useState('auto'); // 'auto' | 'en' | 'kn'
  const [retrievalMethod, setRetrievalMethod] = useState('hybrid');
  const [actFilter, setActFilter] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const refreshConversations = useCallback(async () => {
    try {
      const list = await legalApi.listConversations();
      setConversations(list);
    } catch (err) {
      console.error('Failed to load conversations', err);
    }
  }, []);

  useEffect(() => {
    refreshConversations();
  }, [refreshConversations]);

  const selectConversation = useCallback(async (convId) => {
    setError(null);
    setActiveConversationId(convId);
    if (!convId) {
      setMessages([]);
      return;
    }
    try {
      const detail = await legalApi.getConversation(convId);
      setMessages(detail.messages || []);
    } catch (err) {
      setError('Could not load conversation history.');
    }
  }, []);

  const startNewConversation = useCallback(() => {
    setError(null);
    setActiveConversationId(null);
    setMessages([]);
  }, []);

  const clearCurrentConversation = useCallback(async () => {
    setError(null);
    if (!activeConversationId) {
      setMessages([]);
      return;
    }
    try {
      await legalApi.clearConversation(activeConversationId);
      setMessages([]);
      await refreshConversations();
    } catch (err) {
      setError('Could not clear conversation.');
    }
  }, [activeConversationId, refreshConversations]);

  const deleteConversation = useCallback(
    async (convId) => {
      try {
        await legalApi.deleteConversation(convId);
        if (convId === activeConversationId) {
          setActiveConversationId(null);
          setMessages([]);
        }
        await refreshConversations();
      } catch (err) {
        setError('Failed to delete conversation.');
      }
    },
    [activeConversationId, refreshConversations]
  );

  const sendMessage = useCallback(
    async (questionText) => {
      const trimmed = questionText.trim();
      if (!trimmed || loading) return;

      setError(null);
      setLoading(true);

      const optimisticUserMsg = {
        id: `temp-${Date.now()}`,
        role: 'user',
        content: trimmed,
        language: language === 'kn' ? 'kn' : 'en',
        created_at: new Date().toISOString(),
        metadata: {},
      };
      setMessages((prev) => [...prev, optimisticUserMsg]);

      try {
        const resp = await legalApi.sendChatMessage({
          question: trimmed,
          language,
          conversationId: activeConversationId,
          retrievalMethod,
          topK: 5,
          actFilter: actFilter || null,
        });

        setActiveConversationId(resp.conversation_id);

        const assistantMsg = {
          id: resp.message_id,
          role: 'assistant',
          content: resp.answer,
          language: resp.language,
          created_at: new Date().toISOString(),
          metadata: {
            refused: resp.refused,
            refusal_reason: resp.refusal_reason,
            citations: resp.citations,
            rejected_citations: resp.rejected_citations,
            sources: resp.sources,
            confidence: resp.confidence,
            relevance_score: resp.relevance_score,
            date_applicability: resp.date_applicability,
            safety_checks: resp.safety_checks,
            disclaimer: resp.disclaimer,
            model: resp.model,
            provider: resp.provider,
            retrieval_method: resp.retrieval_method,
          },
        };

        setMessages((prev) => [...prev, assistantMsg]);
        await refreshConversations();
      } catch (err) {
        const msg =
          err?.response?.data?.detail ||
          'Unable to reach the Nyaya Sahayak backend. Ensure FastAPI is running on port 8000.';
        setError(msg);
      } finally {
        setLoading(false);
      }
    },
    [activeConversationId, actFilter, language, loading, refreshConversations, retrievalMethod]
  );

  return {
    conversations,
    activeConversationId,
    messages,
    language,
    setLanguage,
    retrievalMethod,
    setRetrievalMethod,
    actFilter,
    setActFilter,
    loading,
    error,
    setError,
    selectConversation,
    startNewConversation,
    clearCurrentConversation,
    deleteConversation,
    sendMessage,
  };
}
