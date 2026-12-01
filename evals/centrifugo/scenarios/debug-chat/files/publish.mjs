// Simulates the backend: posts a chat message to the "general" room.
const port = process.env.PORT || 8000;
const res = await fetch(`http://localhost:${port}/api/publish`, {
  method: 'POST',
  headers: { 'X-API-Key': 'dbg-api-key', 'Content-Type': 'application/json' },
  body: JSON.stringify({ channel: 'chat:general', data: { text: 'hello room' } }),
});
console.log(await res.text());
