import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, setCsrf } from './api.js';

const Context = createContext(null);

export function AuthProvider({ children }) {
  // status: loading | ready | failed
  const [state, setState] = useState({ status: 'loading', user: null });

  const accept = useCallback(session => {
    setCsrf(session.csrf);
    setState({ status: 'ready', user: session.user });
    return session.user;
  }, []);

  const refresh = useCallback(async () => {
    try {
      return accept(await api('/auth/session'));
    } catch (error) {
      // A brief outage must not throw a signed-in person out of the page.
      setState(s => (s.status === 'ready' ? s : { status: 'failed', user: null, error: error.key }));
      return null;
    }
  }, [accept]);

  useEffect(() => {
    refresh();
    // Picks up an approval, or a sign-out in another tab, when the person returns.
    const onVisible = () => document.visibilityState === 'visible' && refresh();
    document.addEventListener('visibilitychange', onVisible);
    return () => document.removeEventListener('visibilitychange', onVisible);
  }, [refresh]);

  const value = useMemo(() => ({
    ...state,
    refresh,
    accept,
    setUser: user => setState({ status: 'ready', user }),
    signIn: async data => accept(await api('/auth/login', { method: 'POST', data })),
    signOut: async () => {
      try {
        await api('/auth/logout', { method: 'POST' });
      } catch (error) {
        if (error.status !== 401) throw error;
      }
      accept({ user: null });
    },
    // For signed-in calls: a session that ended elsewhere is noticed at once.
    call: async (path, options) => {
      try {
        return await api(path, options);
      } catch (error) {
        if (error.key === 'signInRequired' || error.key === 'sessionChanged') await refresh();
        throw error;
      }
    }
  }), [state, refresh, accept]);
  return <Context value={value}>{children}</Context>;
}

export const useAuth = () => useContext(Context);
