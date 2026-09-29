import React from 'react';

export const Badge = ({ children, variant = 'default', size = 'md', className = '' }) => {
  const variantClasses = {
    default: 'bg-slate-850 text-slate-300 border-slate-700/80',
    primary: 'bg-indigo-950/70 text-indigo-300 border-indigo-800/50',
    success: 'bg-emerald-950/70 text-emerald-300 border-emerald-800/50',
    warning: 'bg-amber-950/70 text-amber-300 border-amber-800/50',
    danger: 'bg-rose-950/70 text-rose-300 border-rose-800/50',
    info: 'bg-sky-950/70 text-sky-300 border-sky-800/50',
  };

  const sizeClasses = {
    sm: 'px-1.5 py-0.5 text-[10px] font-medium tracking-wide',
    md: 'px-2 py-0.5 text-[11px] font-medium',
  };

  return (
    <span
      className={`inline-flex items-center font-medium rounded-md border ${
        variantClasses[variant] || variantClasses.default
      } ${sizeClasses[size] || sizeClasses.md} ${className}`}
    >
      {children}
    </span>
  );
};

export default Badge;
