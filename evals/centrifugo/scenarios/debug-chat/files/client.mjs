// Simulates the browser app: joins the "General" room and prints chat messages.
import { Centrifuge } from 'centrifuge';
import WebSocket from 'ws';
import { connectionToken } from './token.mjs';

const port = process.env.PORT || 8000;
const room = 'General';
const client = new Centrifuge(`ws://localhost:${port}/connection/websocket`, {
  token: connectionToken('user-1'),
  websocket: WebSocket,
});
const sub = client.newSubscription(`Chat:${room}`);
sub.on('publication', (ctx) => {
  console.log('MESSAGE ' + JSON.stringify(ctx.data));
  client.disconnect();
  process.exit(0);
});
client.connect();
sub.subscribe();
