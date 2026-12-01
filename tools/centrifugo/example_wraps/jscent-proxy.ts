// The Express app and the app's own session lookup.
declare const app: import('express').Express;
declare function userFromCookie(cookie: string | null): Promise<{ id: string } | null>;

{{code}}
