"use client";

import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";

export default function CommonControlDetailRedirect() {
  const params = useParams<{ controlId?: string }>();
  const router = useRouter();

  useEffect(() => {
    router.replace(`/controls?control=${encodeURIComponent(params?.controlId ?? "GZ-GOV-001")}`);
  }, [params?.controlId, router]);

  return null;
}
