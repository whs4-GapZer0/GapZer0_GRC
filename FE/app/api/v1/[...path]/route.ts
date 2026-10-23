import type { NextRequest } from "next/server";

async function proxy(request: NextRequest, context: { params: Promise<{ path: string[] }> }) {
  const { path } = await context.params;
  if (!path.length || path.some(part => !/^[a-zA-Z0-9_-]+$/.test(part))) {
    return Response.json({ detail: "Invalid API path" }, { status: 400 });
  }
  const url = new URL("/api/v1/" + path.join("/"), process.env.GRC_API_ORIGIN ?? "http://127.0.0.1:5000");
  url.search = request.nextUrl.search;
  const aiGeneration = request.method === "POST" && path.length === 3 && /^\d{12}$/.test(path[1]) && (
    (path[0] === "instance-controls" && path[2] === "ai-summary") ||
    (path[0] === "instances" && path[2] === "ai-briefing")
  );
  try {
    const headers = new Headers();
    for (const key of ["content-type", "idempotency-key", "if-match", "if-none-match", "authorization", "cookie", "origin"]) {
      const value = request.headers.get(key);
      if (value) headers.set(key, value);
    }
    const upstream = await fetch(url, {
      method: request.method, headers, cache: "no-store", redirect: "manual",
      body: request.method === "POST" || request.method === "PUT" ? await request.text() : undefined,
      signal: AbortSignal.timeout(aiGeneration ? 60000 : 15000),
    });
    const responseHeaders = new Headers({ "content-type": upstream.headers.get("content-type") ?? "application/json", "cache-control": "no-store" });
    if (upstream.headers.has("location")) responseHeaders.set("location", upstream.headers.get("location")!);
    // The 비서냥 feed is polled with If-None-Match; an unchanged feed is a bodyless 304.
    if (upstream.headers.has("etag")) responseHeaders.set("etag", upstream.headers.get("etag")!);
    if (upstream.status === 304) return new Response(null, { status: 304, headers: responseHeaders });
    return new Response(await upstream.text(), { status: upstream.status, headers: responseHeaders });
  } catch {
    return Response.json({ detail: "백엔드에 연결할 수 없습니다. BE/local_run.py를 실행하세요." }, { status: 502 });
  }
}
export const GET = proxy;
export const POST = proxy;
// 연동 설정 saves with PUT (production nginx sends /api/ straight to the API; this proxy is for local runs).
export const PUT = proxy;
