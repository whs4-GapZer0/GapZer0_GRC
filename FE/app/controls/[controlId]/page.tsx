"use client";

import { useEffect } from "react";
import { useParams, useRouter } from "next/navigation";

export default function CommonControlDetailRedirect() {
  const params = useParams<{ controlId?: string }>();
  const router = useRouter();

  useEffect(() => {
    router.replace(`/controls?control=${encodeURIComponent(params?.controlId ?? "GOV-C-01")}`);
  }, [params?.controlId, router]);

  return null;
}
