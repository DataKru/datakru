'use strict';

/**
 * Serves Decap CMS GitHub OAuth at /auth and /callback.
 * Configure via env (see docs/DECAP_CMS.md): ORIGIN, COMPLETE_URL, OAUTH_CLIENT_*, etc.
 */
const http = require('http');
const { createHandlers } = require('netlify-cms-oauth-provider-node');

const port = Number(process.env.PORT) || 3000;

const handlers = createHandlers({}, { useEnv: true });

function send(res, status, headers, body) {
  res.writeHead(status, headers);
  res.end(body);
}

function queryParamsToObject(searchParams) {
  const o = {};
  for (const [k, v] of searchParams.entries()) {
    o[k] = v;
  }
  return o;
}

http
  .createServer(async (req, res) => {
    try {
      const url = new URL(req.url || '/', `http://${req.headers.host}`);
      const path = url.pathname.replace(/\/+$/, '') || '/';

      if (path === '/auth') {
        const params = queryParamsToObject(url.searchParams);
        const authorizationUri = await handlers.begin(params);
        send(res, 302, { Location: authorizationUri }, '');
        return;
      }

      if (path === '/callback') {
        const code = url.searchParams.get('code');
        const html = await handlers.complete(code, {});
        send(res, 200, { 'Content-Type': 'text/html; charset=utf-8' }, html);
        return;
      }

      if (path === '/health' || path === '/healthz') {
        send(res, 200, { 'Content-Type': 'text/plain; charset=utf-8' }, 'ok');
        return;
      }

      send(res, 404, { 'Content-Type': 'text/plain; charset=utf-8' }, 'Not found');
    } catch (err) {
      console.error(err);
      send(res, 500, { 'Content-Type': 'text/plain; charset=utf-8' }, 'Internal error');
    }
  })
  .listen(port, '0.0.0.0', () => {
    console.log(`Decap OAuth proxy listening on ${port}`);
  });
