import React from 'react';

export const Input = ({
  label,
  id,
  type = 'text',
  error,
  helperText,
  icon: Icon = null,
  className = '',
  required = false,
  ...props
}) => {
  return (
    <div className={`w-full ${className}`}>
      {label && (
        <label htmlFor={id} className="block text-xs font-medium text-slate-300 mb-1.5">
          {label} {required && <span className="text-rose-400">*</span>}
        </label>
      )}
      <div className="relative rounded-lg">
        {Icon && (
          <div className="absolute inset-y-0 left-0 pl-3 flex items-center pointer-events-none text-slate-500">
            <Icon className="w-4 h-4" />
          </div>
        )}
        <input
          id={id}
          type={type}
          className={`block w-full rounded-lg bg-slate-950 border ${
            error
              ? 'border-rose-500/80 focus:border-rose-500 focus:ring-1 focus:ring-rose-500/30'
              : 'border-slate-800 focus:border-indigo-500 focus:ring-1 focus:ring-indigo-500/30'
          } ${
            Icon ? 'pl-9' : 'pl-3'
          } pr-3 py-2 text-xs text-slate-100 placeholder-slate-500 focus:outline-none transition-colors`}
          {...props}
        />
      </div>
      {error ? (
        <p className="mt-1.5 text-[11px] text-rose-400 font-medium">{error}</p>
      ) : helperText ? (
        <p className="mt-1.5 text-[11px] text-slate-500">{helperText}</p>
      ) : null}
    </div>
  );
};

export default Input;
