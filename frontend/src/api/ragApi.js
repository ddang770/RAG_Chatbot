const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
).replace(/\/+$/, '');

async function requestJson(path, options = {}) {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  if (!response.ok) {
    let detail = `HTTP ${response.status}`;
    try {
      const errorData = await response.json();
      if (errorData?.detail) {
        detail = typeof errorData.detail === 'string'
          ? errorData.detail
          : JSON.stringify(errorData.detail);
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

export function getApiBaseUrl() {
  return API_BASE_URL;
}

export function checkHealth() {
  return requestJson('/api/health');
}

export function listDocuments() {
  return requestJson('/api/documents');
}

export async function createChatSession(title = 'Tư vấn kiểu tóc') {
  const data = await requestJson('/api/chat/sessions', {
    method: 'POST',
    body: JSON.stringify({ title }),
  });
  return data.session;
}

export async function getSessionMessages(sessionId) {
  const data = await requestJson(`/api/chat/sessions/${sessionId}/messages`);
  return data.messages || [];
}

export function sendSessionMessage(
  sessionId,
  { query, topK = 5, mentionedDocs = null }
) {
  return requestJson(`/api/chat/sessions/${sessionId}/messages`, {
    method: 'POST',
    body: JSON.stringify({
      query,
      top_k: topK,
      mentioned_docs: mentionedDocs,
    }),
  });
}

export function sendStatelessChat({ query, topK = 5, mentionedDocs = null }) {
  return requestJson('/api/chat', {
    method: 'POST',
    body: JSON.stringify({
      query,
      top_k: topK,
      mentioned_docs: mentionedDocs,
    }),
  });
}
