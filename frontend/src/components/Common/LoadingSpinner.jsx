import React from 'react';
import { Loader2 } from 'lucide-react';

export const LoadingSpinner = ({ size = 'md', text = null, className = '' }) => {
  const sizeClasses = {
    sm: 'w-3.5 h-3.5',
    md: 'w-5 h-5',
    lg: 'w-6 h-6',
    xl: 'w-8 h-8',
  };

  return (
    <div className={`flex flex-col items-center justify-center gap-2.5 ${className}`}>
      <Loader2 className={`${sizeClasses[size] || sizeClasses.md} text-indigo-400 animate-spin`} />
      {text && <span className="text-xs font-medium text-slate-400">{text}</span>}
    </div>
  );
};

export default LoadingSpinner;
