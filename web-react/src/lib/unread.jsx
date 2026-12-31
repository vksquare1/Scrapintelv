import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { useAuth } from './auth.jsx';

const Context = createContext({ unread: 0, reload: () => {} });

/** Unread notifications. Asked again on every page change, not on a timer: that would keep idle sessions alive. */
export function UnreadProvider({ children }) {
  const { user, call } = useAuth();
  const { pathname } = useLocation();
  const [unread, setUnread] = useState(0);
  const signedIn = Boolean(user);
  const reload = useCallback(() => {
    if (signedIn) call('/notices/unread').then(data => setUnread(data.unread), () => {}); // Only a badge: keep the old number.
  }, [signedIn, call]);
  useEffect(() => { reload(); }, [signedIn, pathname]);
  return <Context value={{ unread: signedIn ? unread : 0, reload }}>{children}</Context>;
}

export const useUnread = () => useContext(Context);
