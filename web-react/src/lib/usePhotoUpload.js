import { useState } from 'react';
import { useAuth } from './auth.jsx';

const TYPES = ['image/jpeg', 'image/png', 'image/webp'];
const MAX_BYTES = 5_000_000;

/** Uploads a chosen file at once and hands over its id. The server repeats these checks. */
export function usePhotoUpload(onUploaded, setUploading) {
  const { call } = useAuth();
  const [error, setError] = useState('');

  async function choose(event) {
    const input = event.target;
    const file = input.files[0];
    if (!file) return;
    setError('');
    setUploading(true);
    try {
      if (!TYPES.includes(file.type)) throw { key: 'invalidPhoto' };
      if (file.size > MAX_BYTES) throw { key: 'photoTooLarge' };
      onUploaded((await call('/photos', { method: 'POST', file })).id);
    } catch (e) {
      setError(e.key || 'serverError');
    } finally {
      setUploading(false);
      input.value = ''; // Lets the same file be chosen again.
    }
  }
  return { choose, error };
}
