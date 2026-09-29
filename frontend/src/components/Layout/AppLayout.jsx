import React, { useState } from 'react';
import { Outlet, useLocation } from 'react-router-dom';
import Sidebar from './Sidebar';
import Header from './Header';
import ErrorBoundary from '../Common/ErrorBoundary';

export const AppLayout = () => {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const location = useLocation();

  const getPageMeta = (pathname) => {
    switch (pathname) {
      case '/dashboard':
        return { title: 'Dashboard', subtitle: 'Platform overview, metrics, and recent activity' };
      case '/documents':
        return { title: 'Documents', subtitle: 'Upload, inspect, and manage ingested documents' };
      case '/chat':
        return { title: 'Document Chat', subtitle: 'Multi-turn conversational Q&A with grounded citations' };
      case '/summarize':
        return { title: 'Summarization', subtitle: 'Generate structured executive summaries from documents' };
      case '/compare':
        return { title: 'Document Comparison', subtitle: 'Analyze similarities, differences, and conflicts between documents' };
      default:
        return { title: 'DocuMind AI', subtitle: 'Agentic Document Intelligence Platform' };
    }
  };

  const { title, subtitle } = getPageMeta(location.pathname);

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col md:pl-64">
      {/* Navigation Sidebar */}
      <Sidebar isOpen={sidebarOpen} onClose={() => setSidebarOpen(false)} />

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0">
        <Header
          onMenuClick={() => setSidebarOpen(true)}
          title={title}
          subtitle={subtitle}
        />
        <main className="flex-1 p-4 md:p-6 max-w-7xl w-full mx-auto">
          <ErrorBoundary>
            <Outlet />
          </ErrorBoundary>
        </main>
      </div>
    </div>
  );
};

export default AppLayout;
