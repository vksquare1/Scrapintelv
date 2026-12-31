import { useCallback, useEffect, useState } from 'react';
import { Button } from '../components/ui.jsx';
import { useAuth } from './auth.jsx';
import { usePrefs } from './prefs.jsx';

/** A filtered, paged list from the API. Changing a filter goes back to page 1. */
export function useList(path, initial) {
  const { call } = useAuth();
  const [query, setQuery] = useState({ ...initial, page: 1 });
  const [version, setVersion] = useState(0);
  const [state, setState] = useState({ data: null, error: '' });

  useEffect(() => {
    let current = true; // Ignore an older answer that arrives after a newer search.
    const timer = setTimeout(() => {
      call(`${path}?${new URLSearchParams(query)}`).then(
        data => {
          if (!current) return;
          setState({ data, error: '' });
          if (query.page > data.pages) setQuery(q => ({ ...q, page: data.pages }));
        },
        error => current && setState(s => ({ ...s, error: error.key || 'serverError' }))
      );
    }, query.q ? 250 : 0);
    return () => { current = false; clearTimeout(timer); };
  }, [path, query, version]);

  return {
    ...state,
    filter: query,
    setFilter: useCallback(change => setQuery(q => ({ ...q, page: 1, ...change })), []),
    reload: useCallback(() => setVersion(v => v + 1), [])
  };
}

/** Loading, error, empty and paging around a list. `children` renders the items. */
export function ListView({ list, children }) {
  const { t } = usePrefs();
  const { data, error, reload, setFilter } = list;
  return (
    <>
      {error && <div className="form-error" role="alert">{t(error)} <Button onClick={reload}>{t('tryAgain')}</Button></div>}
      {!data ? !error && <p role="status">{t('loading')}</p> : data.items.length ? children(data.items) : <div className="empty">{t('nothingFound')}</div>}
      {data && data.pages > 1 && (
        <div className="toolbar pager">
          <Button disabled={data.page <= 1} onClick={() => setFilter({ page: data.page - 1 })}>{t('prev')}</Button>
          <span>{data.page} / {data.pages}</span>
          <Button disabled={data.page >= data.pages} onClick={() => setFilter({ page: data.page + 1 })}>{t('next')}</Button>
        </div>
      )}
    </>
  );
}

/** Runs one button action at a time and keeps its error for display. */
export function useAction(after) {
  const [state, setState] = useState({ busy: false, error: '' });
  async function run(action) {
    if (state.busy) return;
    setState({ busy: true, error: '' });
    try {
      await action();
      setState({ busy: false, error: '' });
    } catch (error) {
      setState({ busy: false, error: error.key || 'serverError' });
    }
    after?.(); // Also after a failure: the list was probably out of date.
  }
  return { ...state, run };
}
