import React from 'react';
import { AlertCircle, RefreshCw } from 'lucide-react';

export const ErrorMessage = ({ message, onRetry = null, className = '' }) => {
  if (!message) return null;

  return (
    <div
      className={`flex items-start gap-2.5 p-3.5 rounded-lg bg-rose-950/30 border border-rose-900/40 text-rose-200 text-xs ${className}`}
    >
      <AlertCircle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
      <div className="flex-1">
        <p className="font-medium text-rose-300">Operation Error</p>
        <p className="mt-0.5 text-rose-200/90 text-xs leading-relaxed">{message}</p>
        {onRetry && (
          <button
            type="button"
            onClick={onRetry}
            className="mt-2 inline-flex items-center gap-1 text-xs font-semibold text-rose-300 hover:text-rose-200 underline transition-colors"
          >
            <RefreshCw className="w-3 h-3" />
            Try Again
          </button>
        )}
      </div>
    </div>
  );
};

export default ErrorMessage;
