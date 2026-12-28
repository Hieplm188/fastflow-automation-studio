const http = require("node:http");
const fs = require("node:fs");
const path = require("node:path");
const dns = require("node:dns").promises;

const PORT = Number(process.env.PORT || 8080);
const HOST = process.env.K_SERVICE ? "0.0.0.0" : "127.0.0.1";
const PUBLIC_DIR = path.join(__dirname, "public");

const MIME_TYPES = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".png": "image/png",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".csv": "text/csv; charset=utf-8",
};

const DOMAIN_RE = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)+$/i;

function sendJson(res, statusCode, payload) {
  const body = JSON.stringify(payload);
  res.writeHead(statusCode, {
    "Content-Type": "application/json; charset=utf-8",
    "Cache-Control": "no-store",
  });
  res.end(body);
}

function serveFile(res, filePath) {
  const resolved = path.resolve(filePath);
  if (!resolved.startsWith(PUBLIC_DIR)) {
    res.writeHead(403, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Forbidden");
    return;
  }
  fs.readFile(resolved, (err, content) => {
    if (err) {
      res.writeHead(404, { "Content-Type": "text/plain; charset=utf-8" });
      res.end("Not Found");
      return;
    }
    const ext = path.extname(resolved).toLowerCase();
    res.writeHead(200, {
      "Content-Type": MIME_TYPES[ext] || "application/octet-stream",
      "Cache-Control": ext === ".html" ? "no-cache" : "public, max-age=3600",
    });
    res.end(content);
  });
}

async function checkSingleDomain(domain) {
  const clean = String(domain || "").trim().toLowerCase();
  if (!DOMAIN_RE.test(clean) || clean.length > 253) {
    return { domain: clean, valid: false, method: "invalid_format" };
  }
  const timeout = new Promise((_, reject) => setTimeout(() => reject(new Error("timeout")), 2500));
  try {
    const mx = await Promise.race([dns.resolveMx(clean), timeout]);
    if (Array.isArray(mx) && mx.length > 0) {
      return { domain: clean, valid: true, method: "mx" };
    }
  } catch {
    // Fall through to A record lookup
  }
  try {
    const a = await Promise.race([dns.resolve4(clean), timeout]);
    if (Array.isArray(a) && a.length > 0) {
      return { domain: clean, valid: true, method: "a" };
    }
  } catch {
    return { domain: clean, valid: false, method: "unresolved" };
  }
  return { domain: clean, valid: false, method: "unresolved" };
}

function readJsonBody(req, maxBytes = 64 * 1024) {
  return new Promise((resolve, reject) => {
    let raw = "";
    let bytes = 0;
    req.on("data", (chunk) => {
      bytes += chunk.length;
      if (bytes > maxBytes) {
        reject(new Error("Payload too large"));
        req.destroy();
        return;
      }
      raw += chunk.toString("utf8");
    });
    req.on("end", () => {
      try {
        resolve(raw ? JSON.parse(raw) : {});
      } catch {
        reject(new Error("Invalid JSON body"));
      }
    });
    req.on("error", reject);
  });
}

const server = http.createServer(async (req, res) => {
  const parsedUrl = new URL(req.url || "/", `http://${req.headers.host || "localhost"}`);
  const pathname = parsedUrl.pathname;

  if (req.method === "GET" && pathname === "/api/health") {
    return sendJson(res, 200, { status: "ok", service: "fastflow-automation-studio" });
  }

  if (req.method === "POST" && pathname === "/api/check-dns") {
    try {
      const body = await readJsonBody(req);
      const domains = Array.isArray(body.domains) ? [...new Set(body.domains)].slice(0, 40) : [];
      const checks = await Promise.all(domains.map(checkSingleDomain));
      const results = {};
      for (const item of checks) {
        if (item.domain) results[item.domain] = item;
      }
      return sendJson(res, 200, { checked: checks.length, results });
    } catch (err) {
      return sendJson(res, 400, { error: err.message || "Bad Request" });
    }
  }

  if (req.method !== "GET" && req.method !== "HEAD") {
    res.writeHead(405, { "Content-Type": "text/plain; charset=utf-8" });
    res.end("Method Not Allowed");
    return;
  }

  if (pathname === "/" || pathname === "/index.html") {
    return serveFile(res, path.join(PUBLIC_DIR, "index.html"));
  }
  if (pathname === "/lead-audit" || pathname === "/lead-audit.html") {
    return serveFile(res, path.join(PUBLIC_DIR, "lead-audit.html"));
  }
  if (pathname === "/quote-studio" || pathname === "/quote-studio.html") {
    return serveFile(res, path.join(PUBLIC_DIR, "quote-studio.html"));
  }

  const safePath = path.normalize(pathname).replace(/^(\.\.[/\\])+/, "");
  return serveFile(res, path.join(PUBLIC_DIR, safePath));
});

server.listen(PORT, HOST, () => {
  console.log(`FastFlow Automation Studio listening on http://localhost:${PORT}`);
});
