import { NextRequest, NextResponse } from "next/server";

const _RAW_BACKEND_URL = (process.env.BACKEND_URL || "http://127.0.0.1:8000").replace(/\/+$/, "");
const BACKEND_URL = /^https?:\/\//i.test(_RAW_BACKEND_URL)
  ? _RAW_BACKEND_URL
  : `http://${_RAW_BACKEND_URL}`;

export async function POST(req: NextRequest) {
  const body = await req.json();
  const res = await fetch(`${BACKEND_URL}/api/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });

  const data = await res.json();
  if (!res.ok) {
    return NextResponse.json(data, { status: res.status });
  }

  const isSecure =
    process.env.COOKIE_SECURE === "true" ||
    req.headers.get("x-forwarded-proto") === "https" ||
    req.nextUrl.protocol === "https:";
  const response = NextResponse.json({ ok: true }, { status: 201 });
  response.cookies.set("tg_token", data.access_token, {
    httpOnly: true,
    sameSite: "lax",
    secure: isSecure,
    path: "/",
    maxAge: 60 * 60 * 24,
  });
  return response;
}
