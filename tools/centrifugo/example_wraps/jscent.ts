// Names the fragments take from earlier blocks or from the app.
import type { Client as JscentClient } from 'jscent';
declare const client: JscentClient;
declare const data: { text: string };
declare const channels: string[];
declare const messageId: string;
declare const secret: string;
declare function handle(data: unknown, position: unknown): void;

{{code}}
