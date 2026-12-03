import React, { useState, useEffect, useCallback } from 'react';
import Sidebar from './components/Sidebar';
import Header from './components/Header';
import SectionModal from './components/SectionModal';
import ChatPage from './pages/ChatPage';
import ActsBrowserPage from './pages/ActsBrowserPage';
import RetrievalLabPage from './pages/RetrievalLabPage';
import SummarizerPage from './pages/SummarizerPage';
import EvaluationPage from './pages/EvaluationPage';
import HistoryPage from './pages/HistoryPage';
import UploadPage from './pages/UploadPage';
import GraphsPage from './pages/GraphsPage';
import SettingsPage from './pages/SettingsPage';
import { useChat } from './hooks/useChat';
import legalApi from './services/api';

export default function App() {
  const [activeTab, setActiveTab] = useState('chat');
  const [mobileOpen, setMobileOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const [modalSection, setModalSection] = useState(null);

  const chat = useChat();

  useEffect(() => {
    legalApi
      .getHealth()
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  const handleOpenSection = useCallback(async (sectionId) => {
    try {
      const detail = await legalApi.getSectionById(sectionId);
      setModalSection(detail);
    } catch (err) {
      console.error('Failed to load section:', sectionId, err);
    }
  }, []);

  return (
    <div className="flex h-screen overflow-hidden bg-stone-50">
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        conversations={chat.conversations}
        activeConversationId={chat.activeConversationId}
        onSelectConversation={chat.selectConversation}
        onNewConversation={chat.startNewConversation}
        onDeleteConversation={chat.deleteConversation}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          activeTab={activeTab}
          language={chat.language}
          setLanguage={chat.setLanguage}
          retrievalMethod={chat.retrievalMethod}
          setRetrievalMethod={chat.setRetrievalMethod}
          health={health}
          onOpenMobile={() => setMobileOpen(true)}
        />

        <main className="min-h-0 flex-1 overflow-hidden">
          {activeTab === 'chat' && (
            <ChatPage
              messages={chat.messages}
              language={chat.language}
              actFilter={chat.actFilter}
              setActFilter={chat.setActFilter}
              loading={chat.loading}
              error={chat.error}
              onSendMessage={chat.sendMessage}
              onClearConversation={chat.clearCurrentConversation}
              onOpenSection={handleOpenSection}
            />
          )}
          {activeTab === 'acts' && <ActsBrowserPage onOpenSection={handleOpenSection} />}
          {activeTab === 'retrieval' && <RetrievalLabPage onOpenSection={handleOpenSection} />}
          {activeTab === 'summarizer' && <SummarizerPage />}
          {activeTab === 'evaluation' && <EvaluationPage />}
          {activeTab === 'history' && <HistoryPage />}
          {activeTab === 'upload' && <UploadPage />}
          {activeTab === 'graphs' && <GraphsPage />}
          {activeTab === 'settings' && <SettingsPage health={health} />}
        </main>
      </div>

      <SectionModal section={modalSection} onClose={() => setModalSection(null)} />
    </div>
  );
}
