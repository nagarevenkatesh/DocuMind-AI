import React, { useEffect, useState } from 'react';
import { Menu, Activity, Database } from 'lucide-react';
import api from '../../services/api';

export const Header = ({ onMenuClick, title, subtitle }) => {
  const [health, setHealth] = useState({ status: 'checking', database: 'checking' });

  useEffect(() => {
    let isMounted = true;
    const checkHealth = async () => {
      try {
        const data = await api.get('/health');
        if (isMounted) {
          setHealth({
            status: data?.status || 'healthy',
            database: data?.database || 'connected',
          });
        }
      } catch (err) {
        if (isMounted) {
          setHealth({ status: 'offline', database: 'disconnected' });
        }
      }
    };

    checkHealth();
    const interval = setInterval(checkHealth, 30000);
    return () => {
      isMounted = false;
      clearInterval(interval);
    };
  }, []);

  return (
    <header className="h-14 bg-slate-900 border-b border-slate-800 sticky top-0 z-30 px-4 md:px-6 flex items-center justify-between">
      {/* Title & Mobile Toggle */}
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onMenuClick}
          className="p-1.5 rounded-lg text-slate-400 hover:text-slate-200 hover:bg-slate-800 md:hidden transition-colors"
          aria-label="Open sidebar"
        >
          <Menu className="w-5 h-5" />
        </button>
        <div className="min-w-0">
          <h2 className="text-sm font-semibold text-slate-100 truncate">{title}</h2>
          {subtitle && (
            <p className="text-[11px] text-slate-400 hidden sm:block truncate">{subtitle}</p>
          )}
        </div>
      </div>

      {/* System Status Indicators */}
      <div className="flex items-center gap-2 text-xs shrink-0">
        {/* PostgreSQL status */}
        <div className="hidden sm:flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-850 border border-slate-800 text-slate-400 text-[11px]">
          <Database className="w-3 h-3 text-slate-400" />
          <span>DB:</span>
          <span
            className={`font-mono font-medium ${
              health.database === 'connected' ? 'text-emerald-400' : 'text-amber-400'
            }`}
          >
            {health.database}
          </span>
        </div>

        {/* Backend API health status */}
        <div className="flex items-center gap-1.5 px-2.5 py-1 rounded-md bg-slate-850 border border-slate-800 text-slate-400 text-[11px]">
          <Activity
            className={`w-3 h-3 ${
              health.status === 'healthy' ? 'text-emerald-400' : 'text-rose-400'
            }`}
          />
          <span className="hidden md:inline">API:</span>
          <span
            className={`font-mono font-medium ${
              health.status === 'healthy' ? 'text-emerald-400' : 'text-rose-400'
            }`}
          >
            {health.status}
          </span>
        </div>
      </div>
    </header>
  );
};

export default Header;
