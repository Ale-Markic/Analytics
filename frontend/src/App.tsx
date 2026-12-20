import React, { useCallback, useEffect, useState } from 'react';
import { api } from './api/client';
import { AppShell, type ToastItem } from './components/layout/AppShell';
import type { AppView, Match } from './types/domain';
import { AnalysisStationView } from './views/AnalysisStationView';
import { MatchLibraryView } from './views/MatchLibraryView';
import { TacticalDashboardView } from './views/TacticalDashboardView';
import { ValidationQueueView } from './views/ValidationQueueView';

export const App: React.FC = () => {
  const [activeView, setActiveView] = useState<AppView>('library');
  const [matches, setMatches] = useState<Match[]>([]);
  const [selectedMatchId, setSelectedMatchId] = useState<number | null>(null);
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const pushToast = useCallback((toast: Omit<ToastItem, 'id'>) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { ...toast, id }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 6500);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const refreshMatches = useCallback(async () => {
    try {
      const list = await api.listMatches();
      setMatches(list);
      setSelectedMatchId((prev) =>
        prev && list.some((m) => m.id === prev) ? prev : (list[0]?.id ?? null),
      );
    } catch {
      // backend may still be starting
    }
  }, []);

  useEffect(() => {
    refreshMatches();
  }, [refreshMatches]);

  const activeMatch = matches.find((m) => m.id === selectedMatchId) ?? null;

  return (
    <AppShell
      activeView={activeView}
      onChangeView={setActiveView}
      matches={matches}
      selectedMatchId={selectedMatchId}
      onSelectMatch={setSelectedMatchId}
      toasts={toasts}
      onDismissToast={dismissToast}
    >
      {activeView === 'library' && (
        <MatchLibraryView
          matches={matches}
          selectedMatchId={selectedMatchId}
          onSelectMatch={setSelectedMatchId}
          onMatchesChanged={refreshMatches}
          onNavigate={setActiveView}
          onToast={pushToast}
        />
      )}
      {activeView === 'analysis' && (
        <AnalysisStationView
          match={activeMatch}
          onRefreshMatches={refreshMatches}
          onNavigate={setActiveView}
          onToast={pushToast}
        />
      )}
      {activeView === 'dashboard' && (
        <TacticalDashboardView match={activeMatch} onNavigate={setActiveView} />
      )}
      {activeView === 'validation' && (
        <ValidationQueueView
          match={activeMatch}
          onRefreshMatches={refreshMatches}
          onNavigate={setActiveView}
          onToast={pushToast}
        />
      )}
    </AppShell>
  );
};

export default App;
