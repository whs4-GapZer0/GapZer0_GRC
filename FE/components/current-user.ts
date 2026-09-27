"use client";

import { useEffect, useState } from "react";

export type CurrentUser = {
  subject: string;
  email: string;
  display_name: string;
};

function isCurrentUser(value: unknown): value is CurrentUser {
  if (!value || typeof value !== "object") return false;

  const user = value as Record<string, unknown>;
  return ["subject", "email", "display_name"].every((key) => typeof user[key] === "string" && user[key].trim().length > 0);
}

function signInAgain() {
  const returnTo = `${window.location.pathname}${window.location.search}${window.location.hash}`;
  // This is a Flask SAML endpoint, not a client-side page. It must perform a
  // full navigation so the IdP redirect and pending session cookie are handled
  // by the browser.
  // eslint-disable-next-line @next/next/no-location-assign-relative-destination
  window.location.href = `/api/auth/login?return_to=${encodeURIComponent(returnTo)}`;
}

export function useCurrentUser() {
  const [user, setUser] = useState<CurrentUser | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function loadCurrentUser() {
      try {
        const response = await fetch("/api/auth/session", {
          cache: "no-store",
          credentials: "same-origin",
          signal: controller.signal,
        });
        if (response.status === 401) { signInAgain(); return; }
        const payload: unknown = await response.json();

        if (!response.ok || !isCurrentUser(payload)) {
          throw new Error("The authenticated user session is unavailable.");
        }
        setUser(payload);
      } catch (error) {
        if (error instanceof DOMException && error.name === "AbortError") return;
        console.error("사용자 정보를 불러오지 못했습니다. 백엔드 연결을 확인하세요.");
      }
    }

    void loadCurrentUser();
    return () => controller.abort();
  }, []);

  return user;
}

export function currentUserName(user: CurrentUser | null) {
  return user?.display_name ?? "사용자";
}

export function currentUserEmail(user: CurrentUser | null) {
  return user?.email ?? "프로필 정보를 불러오는 중";
}

export function currentUserInitial(user: CurrentUser | null) {
  return Array.from(currentUserName(user).trim())[0] ?? "?";
}
