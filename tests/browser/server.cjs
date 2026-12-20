const http = require('node:http');
const fs = require('node:fs');
const path = require('node:path');
const siteDir = process.env.SITE_DIR || path.resolve(__dirname, '../../frontend');
http.createServer((req, res) => {
  const file = new URL(req.url, 'http://127.0.0.1').pathname;
  const files = { '/': 'index.html', '/index.html': 'index.html', '/guest.html': 'guest.html', '/guest.js': 'guest.js' };
  if (!files[file]) { res.writeHead(404); res.end(); return; }
  res.setHeader('Content-Type', file.endsWith('.js') ? 'text/javascript' : 'text/html; charset=utf-8');
  fs.createReadStream(path.join(siteDir, files[file])).pipe(res);
}).listen(3100, '127.0.0.1');
