import { cookies } from "next/headers";
import { NextRequest, NextResponse } from "next/server";

const _RAW_BACKEND_URL = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
const BACKEND_URL = /^https?:\/\//i.test(_RAW_BACKEND_URL)
  ? _RAW_BACKEND_URL
  : `http://${_RAW_BACKEND_URL}`;

const ALLOWED_PREFIXES = [
  "health",
  "auth/me",
  "auth/mcp-token",
  "restaurants",
  "dishes",
  "cart",
  "orders",
  "group-orders",
  "chat",
  "recommendations",
  "preferences",
  "stats",
  "voice",
  "admin/observability",
  "admin/operations",
];

function isAllowedPath(segments: string[]): boolean {
  if (!segments.length) return false;
  for (const seg of segments) {
    if (!seg || seg === "." || seg === ".." || seg.includes("..") || seg.includes("/") || seg.includes("\\")) {
      return false;
    }
  }
  const joined = segments.join("/");
  return ALLOWED_PREFIXES.some((prefix) => joined === prefix || joined.startsWith(`${prefix}/`));
}

async function handleProxy(
  req: NextRequest,
  context: { params: Promise<{ path: string[] }> }
) {
  const { path } = await context.params;
  if (!isAllowedPath(path)) {
    return NextResponse.json({ detail: "Proxy path not allowed" }, { status: 403 });
  }
  const cookieStore = await cookies();
  const token = cookieStore.get("tg_token")?.value;

  const targetUrl = new URL(`${BACKEND_URL}/api/${path.join("/")}`);
  req.nextUrl.searchParams.forEach((value, key) => {
    targetUrl.searchParams.append(key, value);
  });

  const headers: Record<string, string> = {};
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  const contentType = req.headers.get("content-type");
  if (contentType) {
    headers["Content-Type"] = contentType;
  }
  const participantToken = req.headers.get("x-participant-token");
  if (participantToken) {
    headers["x-participant-token"] = participantToken;
  }

  const hasBody = !["GET", "HEAD"].includes(req.method);
  const isMultipart = Boolean(contentType && contentType.toLowerCase().includes("multipart/form-data"));
  const body = hasBody ? (isMultipart ? await req.arrayBuffer() : await req.text()) : undefined;

  const backendRes = await fetch(targetUrl.toString(), {
    method: req.method,
    headers,
    body,
  });

  const resContentType = backendRes.headers.get("content-type") || "";
  if (resContentType.includes("text/event-stream") && backendRes.body) {
    return new NextResponse(backendRes.body, {
      status: backendRes.status,
      headers: {
        "Content-Type": "text/event-stream",
        "Cache-Control": "no-cache",
        Connection: "keep-alive",
      },
    });
  }

  const text = await backendRes.text();
  return new NextResponse(text, {
    status: backendRes.status,
    headers: { "Content-Type": resContentType || "application/json" },
  });
}

export const GET = handleProxy;
export const POST = handleProxy;
export const PATCH = handleProxy;
export const DELETE = handleProxy;
