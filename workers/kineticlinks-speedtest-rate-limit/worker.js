// worker.mjs
var worker_default = {
  async fetch(request, env) {
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/$/, "");
    const ip = request.headers.get("CF-Connecting-IP");
    if (url.hostname === "speedtest.kineticlinks.net" && path === "/api/probe" && request.method === "POST" && ip) {
      let result;
      try {
        result = await env.SPEEDTEST_LIMIT.limit({ key: ip });
      } catch {
      }
      if (result?.success === false) {
        return Response.json(
          { error: "rate_limited", message: "\u6E2C\u901F\u592A\u983B\u7E41\uFF0C\u8ACB\u7A0D\u5019\u518D\u8A66\u3002" },
          { status: 429, headers: { "Cache-Control": "no-store", "Retry-After": "60" } }
        );
      }
    }
    return fetch(request);
  }
};
export {
  worker_default as default
};
//# sourceMappingURL=worker.js.map
