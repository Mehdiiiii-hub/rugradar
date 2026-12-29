// The local server is the only thing this page talks to.

async function read(response) {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new Error(data.error || `The server answered ${response.status}.`);
  return data;
}

const post = (url, body) =>
  fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });

export const getStatus = () => fetch('/api/status').then(read);
export const getCases = () => fetch('/api/cases').then(read);
export const getTraps = () => fetch('/api/traps').then(read);
export const getCase = (source, file) =>
  fetch(`/api/cases/${source}/${encodeURIComponent(file)}`).then(read);
export const openCase = data => post('/api/open', data).then(read);
export const getReport = (source, file, ai) => post('/api/report', { source, file, ai }).then(read);

/** Scan a token. `onCheck(check, status)` is called while the chain is being read. */
export async function scan(mint, onCheck) {
  const response = await post('/api/scan', { mint });
  if (!response.ok) await read(response);
  const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
  let buffer = '';
  for (;;) {
    const { value, done } = await reader.read();
    buffer += value ?? '';
    const lines = buffer.split('\n');
    buffer = lines.pop();
    for (const line of lines) {
      const event = JSON.parse(line);
      if (event.error) throw new Error(event.error);
      if (event.result) return { analysis: event.result, file: event.file };
      onCheck(event.check, event.status);
    }
    if (done) throw new Error('The scan stopped before the end. Try again.');
  }
}
