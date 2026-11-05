const API_BASE = '';

export async function getPublicBoot() {
  const res = await fetch(`${API_BASE}/public/boot`);
  if (!res.ok) throw new Error('Failed to load boot payload');
  return res.json();
}

export async function selectPersona(personaId) {
  const res = await fetch(`${API_BASE}/public/select-persona`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ persona_id: personaId }),
  });
  if (!res.ok) throw new Error('Failed to select persona');
  return res.json();
}

export async function sendChatMessage(message, sessionId) {
  const res = await fetch(`${API_BASE}/public/chat`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ message, session_id: sessionId }),
  });
  if (!res.ok) throw new Error('Failed to send message');
  return res.json();
}
