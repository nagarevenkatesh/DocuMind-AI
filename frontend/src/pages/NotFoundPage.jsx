import React from 'react';
import { useNavigate } from 'react-router-dom';
import { FileQuestion, Home } from 'lucide-react';
import Button from '../components/Common/Button';

export const NotFoundPage = () => {
  const navigate = useNavigate();

  return (
    <div className="min-h-screen bg-slate-950 flex flex-col items-center justify-center p-6 text-center">
      <div className="w-12 h-12 rounded-lg bg-slate-900 border border-slate-800 flex items-center justify-center text-slate-400 mb-3">
        <FileQuestion className="w-6 h-6" />
      </div>
      <h1 className="text-base font-bold text-white tracking-tight">404 — Page Not Found</h1>
      <p className="text-xs text-slate-400 max-w-sm mt-1.5 mb-5 leading-relaxed">
        The requested route does not exist in the DocuMind workspace.
      </p>
      <Button
        variant="primary"
        size="md"
        icon={Home}
        onClick={() => navigate('/dashboard')}
      >
        Return to Dashboard
      </Button>
    </div>
  );
};

export default NotFoundPage;
