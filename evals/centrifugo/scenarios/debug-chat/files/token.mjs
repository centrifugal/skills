import crypto from 'crypto';
const b64 = o => Buffer.from(JSON.stringify(o)).toString('base64url');
export function connectionToken(user) {
  const head = b64({ alg: 'HS256', typ: 'JWT' });
  const body = b64({ sub: user, exp: Math.floor(Date.now() / 1000) + 3600 });
  const sig = crypto.createHmac('sha256', 'dbg-secret-0123456789abcdef0123456').update(head + '.' + body).digest('base64url');
  return `${head}.${body}.${sig}`;
}
