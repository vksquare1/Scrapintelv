export class ApiError extends Error {
  constructor(key, status, fields = {}) {
    super(key);
    this.key = key;
    this.status = status;
    this.fields = fields;
  }
}

let csrf = '';
export const setCsrf = value => { csrf = value || ''; };

export async function api(path, { method = 'GET', data, file } = {}) {
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      credentials: 'same-origin',
      headers: {
        ...(method === 'GET' ? {} : { 'X-CSRF-Token': csrf }),
        ...(data ? { 'Content-Type': 'application/json' } : file ? { 'Content-Type': file.type } : {})
      },
      ...(data ? { body: JSON.stringify(data) } : file ? { body: file } : {})
    });
  } catch {
    throw new ApiError('offlineError', 0);
  }
  const body = await response.json().catch(() => null);
  if (!response.ok || body === null) throw new ApiError(body?.error || 'serverError', response.status, body?.fields);
  return body;
}
