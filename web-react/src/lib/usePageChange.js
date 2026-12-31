import { useEffect, useRef } from 'react';

/** Titles the browser tab after the page's heading and, after navigating, moves the focus there.
 *  Without this, a screen reader says nothing when a link swaps the page. */
export function usePageChange(pathname) {
  const firstPage = useRef(pathname);
  useEffect(() => {
    let moveFocus = firstPage.current !== pathname;
    firstPage.current = null;
    const update = () => {
      const heading = document.querySelector('main h1');
      if (!heading) return; // Still loading.
      const title = `${heading.textContent} · ScrapIntel${/^\/(app|login|register|verify-email|forgot-password|reset-password)/.test(pathname) ? ' Portal' : ''}`;
      if (document.title !== title) document.title = title;
      if (moveFocus) {
        moveFocus = false;
        window.scrollTo(0, 0);
        heading.tabIndex = -1;
        heading.focus({ preventScroll: true });
      }
    };
    update();
    const observer = new MutationObserver(update);
    observer.observe(document.getElementById('root'), { childList: true, characterData: true, subtree: true });
    return () => observer.disconnect();
  }, [pathname]);
}
