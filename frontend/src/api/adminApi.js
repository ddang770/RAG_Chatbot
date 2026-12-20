import { getApiBaseUrl } from './ragApi';

const TOKEN_STORAGE_KEY = 'crown_barber_admin_token';

export function getStoredAdminToken() {
  return localStorage.getItem(TOKEN_STORAGE_KEY) || '';
}

export function setStoredAdminToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

async function adminRequest(path, options = {}) {
  const token = getStoredAdminToken();
  const isFormData = options.body instanceof FormData;
  const headers = {
    ...(isFormData ? {} : { 'Content-Type': 'application/json' }),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {}),
  };

  const response = await fetch(`${getApiBaseUrl()}${path}`, {
    ...options,
    headers,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errJson = await response.json();
      if (errJson?.detail) {
        detail = typeof errJson.detail === 'string'
          ? errJson.detail
          : JSON.stringify(errJson.detail);
      }
    } catch {
      // Ignore non-JSON error bodies
    }
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }

  return response.json();
}

export async function adminLogin(username, password) {
  const data = await adminRequest('/api/admin/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  });
  setStoredAdminToken(data.access_token);
  return data;
}

export function adminVerifyMe() {
  return adminRequest('/api/admin/auth/me');
}

export async function adminLogout() {
  try {
    await adminRequest('/api/admin/auth/logout', { method: 'POST' });
  } catch {
    // Ignore network errors on logout
  } finally {
    setStoredAdminToken('');
  }
}

export function getAdminStats() {
  return adminRequest('/api/admin/documents/stats');
}

export function listAdminDocuments({ search = '', limit = 20, offset = 0 } = {}) {
  const params = new URLSearchParams();
  if (search.trim()) params.set('search', search.trim());
  params.set('limit', String(limit));
  params.set('offset', String(offset));
  return adminRequest(`/api/admin/documents?${params.toString()}`);
}

export function getAdminDocumentChunks(title, { limit = 30, offset = 0 } = {}) {
  const params = new URLSearchParams({
    limit: String(limit),
    offset: String(offset),
  });
  return adminRequest(
    `/api/admin/documents/${encodeURIComponent(title)}/chunks?${params.toString()}`
  );
}

export function uploadAdminDocument(file, { overwrite = true } = {}) {
  const formData = new FormData();
  formData.append('file', file);
  return adminRequest(`/api/admin/documents/upload?overwrite=${overwrite}`, {
    method: 'POST',
    body: formData,
  });
}

export function uploadAdminDocumentsBatch(files, { overwrite = true } = {}) {
  const formData = new FormData();
  for (const file of files) {
    formData.append('files', file);
  }
  return adminRequest(`/api/admin/documents/upload-batch?overwrite=${overwrite}`, {
    method: 'POST',
    body: formData,
  });
}

export function replaceAdminDocument(title, file) {
  const formData = new FormData();
  formData.append('file', file);
  return adminRequest(`/api/admin/documents/${encodeURIComponent(title)}`, {
    method: 'PUT',
    body: formData,
  });
}

export function renameAdminDocument(title, newTitle) {
  return adminRequest(`/api/admin/documents/${encodeURIComponent(title)}`, {
    method: 'PATCH',
    body: JSON.stringify({ new_title: newTitle }),
  });
}

export function deleteAdminDocument(title) {
  return adminRequest(`/api/admin/documents/${encodeURIComponent(title)}`, {
    method: 'DELETE',
  });
}

export function bulkDeleteAdminDocuments(titles) {
  return adminRequest('/api/admin/documents/bulk-delete', {
    method: 'POST',
    body: JSON.stringify({ titles }),
  });
}

export function getAdminUsage({ days = 30, recentLimit = 20 } = {}) {
  const params = new URLSearchParams({
    days: String(days),
    recent_limit: String(recentLimit),
  });
  return adminRequest(`/api/admin/usage?${params.toString()}`);
}

export function resetAdminUsage() {
  return adminRequest('/api/admin/usage', { method: 'DELETE' });
}
