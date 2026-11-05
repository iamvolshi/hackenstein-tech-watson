// Built file — do not hand-edit.
// Source: devsnitcher/redaction/ (ArchePersona/devsnitcher @
// 9b12f5719b97e2a30c3e12b3b97b95b35a025cc4, vendored verbatim in
// this repo). Built by extension/build-redaction.sh from
// extension/redaction-entry.ts. Rebuild after any change to
// devsnitcher/redaction/; this bundle is what the observer
// actually runs.
(() => {
  var __defProp = Object.defineProperty;
  var __returnValue = (v) => v;
  function __exportSetter(name, newValue) {
    this[name] = __returnValue.bind(null, newValue);
  }
  var __export = (target, all) => {
    for (var name in all)
      __defProp(target, name, {
        get: all[name],
        enumerable: true,
        configurable: true,
        set: __exportSetter.bind(all, name)
      });
  };

  // devsnitcher/redaction/index.ts
  var exports_redaction = {};
  __export(exports_redaction, {
    redactConsoleEntry: () => redactConsoleEntry,
    redactCookieString: () => redactCookieString,
    redactDomContext: () => redactDomContext,
    redactEvidence: () => redactEvidence,
    redactHeaders: () => redactHeaders,
    redactJsErrorEntry: () => redactJsErrorEntry,
    redactNetworkEntry: () => redactNetworkEntry,
    redactText: () => redactText,
    redactTokens: () => redactTokens,
    redactUrl: () => redactUrl,
    redactUrlsInText: () => redactUrlsInText
  });

  // devsnitcher/redaction/headers.ts
  var SENSITIVE_HEADER_NAMES = new Set([
    "authorization",
    "proxy-authorization",
    "cookie",
    "set-cookie",
    "x-api-key",
    "x-auth-token",
    "x-csrf-token",
    "x-xsrf-token",
    "api-key"
  ]);
  var REDACTED = "[REDACTED]";
  function redactHeaderValue(name, _value) {
    return SENSITIVE_HEADER_NAMES.has(name.toLowerCase()) ? REDACTED : _value;
  }
  function redactHeaders(headers) {
    const out = {};
    for (const [name, value] of Object.entries(headers)) {
      out[name] = redactHeaderValue(name, value);
    }
    return out;
  }

  // devsnitcher/redaction/cookies.ts
  var REDACTED2 = "[REDACTED]";
  var COOKIE_KV_RE = /(?:^|[;&]\s*)([a-z0-9_-]+)=([^;]+)/gi;
  var SENSITIVE_COOKIE_NAMES = new Set([
    "session",
    "sessionid",
    "sid",
    "jsessionid",
    "asp.net_sessionid",
    "phpsessid",
    "token",
    "accesstoken",
    "access_token",
    "refreshtoken",
    "refresh_token",
    "authtoken",
    "auth",
    "csrf",
    "xsrf",
    "jwt"
  ]);
  function redactCookieString(cookie) {
    if (!cookie)
      return cookie;
    return cookie.replace(COOKIE_KV_RE, (_match, name, _value) => {
      if (SENSITIVE_COOKIE_NAMES.has(name.toLowerCase())) {
        return `${name}=${REDACTED2}`;
      }
      return _match;
    });
  }

  // devsnitcher/redaction/tokens.ts
  var REDACTED3 = "[REDACTED]";
  var BEARER_RE = /(bearer\s+)([A-Za-z0-9._~+/=-]+)/gi;
  var BASIC_AUTH_RE = /(basic\s+)([A-Za-z0-9._~+/=-]+)(:?==?)/gi;
  var KEY_NAMES = [
    "password",
    "passwd",
    "pwd",
    "secret",
    "api_key",
    "apikey",
    "api-key",
    "access_token",
    "accesstoken",
    "refresh_token",
    "refreshtoken",
    "id_token",
    "authtoken",
    "auth_token",
    "client_secret",
    "clientsecret",
    "private_key",
    "privatekey",
    "session_token",
    "sessiontoken"
  ].join("|");
  var KEY_VALUE_RE = new RegExp(`(["']?(?:${KEY_NAMES})["']?\\s*[:=]\\s*)(["']?)[^"'}\\s,]+(\\2)`, "gi");
  function redactTokens(text) {
    if (!text)
      return text;
    let out = text.replace(BEARER_RE, `$1${REDACTED3}`);
    out = out.replace(BASIC_AUTH_RE, `$1${REDACTED3}$3`);
    out = out.replace(KEY_VALUE_RE, `$1$2${REDACTED3}$3`);
    return out;
  }

  // devsnitcher/redaction/urls.ts
  var SENSITIVE_QUERY_PARAMS = new Set([
    "token",
    "access_token",
    "accesstoken",
    "refresh_token",
    "refreshtoken",
    "api_key",
    "apikey",
    "api-key",
    "key",
    "secret",
    "password",
    "pwd",
    "auth",
    "authorization",
    "code",
    "session",
    "sessionid",
    "sid",
    "jwt",
    "id_token",
    "private_key"
  ]);
  var REDACTED4 = "[REDACTED]";
  function redactUrl(input) {
    if (!input)
      return { url: input, query: {} };
    try {
      const url = new URL(input);
      const query = {};
      for (const [name, value] of new URLSearchParams(url.search).entries()) {
        if (SENSITIVE_QUERY_PARAMS.has(name.toLowerCase())) {
          query[name] = REDACTED4;
        } else {
          query[name] = value;
        }
      }
      const redactedSearch = redactComponent(url.search);
      const searchModified = redactedSearch !== url.search;
      const hashBody = url.hash.startsWith("#") ? url.hash.slice(1) : url.hash;
      const redactedHashBody = redactComponent(hashBody);
      const hashModified = redactedHashBody !== hashBody;
      const redactedHash = "#" + redactedHashBody;
      let out;
      if (!searchModified && !hashModified) {
        out = input;
      } else {
        out = url.origin + url.pathname + (searchModified ? redactedSearch : url.search) + (hashModified ? redactedHash : url.hash);
      }
      return { url: out, query };
    } catch {
      return { url: input, query: {} };
    }
  }
  function redactComponent(raw) {
    if (!raw)
      return raw;
    let prefix = "";
    let body = raw;
    if (body.startsWith("?")) {
      prefix = "?";
      body = body.slice(1);
    }
    let modified = false;
    const parts = body.split("&").map((segment) => {
      const eq = segment.indexOf("=");
      if (eq === -1)
        return segment;
      const nameRaw = segment.slice(0, eq);
      let name = nameRaw;
      try {
        name = decodeURIComponent(nameRaw);
      } catch {}
      if (!SENSITIVE_QUERY_PARAMS.has(name.toLowerCase()))
        return segment;
      modified = true;
      return nameRaw + "=" + REDACTED4;
    });
    if (!modified)
      return raw;
    return prefix + parts.join("&");
  }
  function redactUrlsInText(text) {
    if (!text)
      return text;
    const urlRe = /(https?:\/\/[^\s"'<>]+)/g;
    return text.replace(urlRe, (m) => redactUrl(m).url);
  }

  // devsnitcher/redaction/index.ts
  function redactText(text) {
    return redactTokens(redactUrlsInText(text));
  }
  function redactStack(stack) {
    return redactTokens(redactUrlsInText(stack));
  }
  function redactNetworkEntry(entry) {
    return {
      ...entry,
      url: redactUrl(entry.url).url,
      requestHeaders: redactHeaders(entry.requestHeaders),
      responsePreview: redactTokens(redactUrlsInText(entry.responsePreview))
    };
  }
  function redactConsoleEntry(entry) {
    return {
      ...entry,
      message: redactText(entry.message),
      stack: entry.stack ? redactStack(entry.stack) : undefined
    };
  }
  function redactJsErrorEntry(entry) {
    return {
      ...entry,
      message: redactText(entry.message),
      stack: entry.stack ? redactStack(entry.stack) : entry.stack
    };
  }
  function redactDomContext(dom) {
    return {
      ...dom,
      html: redactText(dom.html),
      className: dom.className
    };
  }
  function redactEvidence(evidence) {
    return {
      ...evidence,
      console: evidence.console.map(redactConsoleEntry),
      network: evidence.network.map(redactNetworkEntry),
      jsErrors: evidence.jsErrors.map(redactJsErrorEntry),
      dom: evidence.dom ? redactDomContext(evidence.dom) : null
    };
  }

  // extension/redaction-entry.ts
  globalThis.DevsnitcherRedaction = exports_redaction;
})();
