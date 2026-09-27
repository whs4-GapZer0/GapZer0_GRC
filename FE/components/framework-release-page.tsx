"use client";

import { useEffect, useState } from "react";
import { getFrameworkRelease, type FrameworkRelease } from "@/lib/api-framework-service";
import { FrameworkError } from "@/components/framework-navigation";
import { CommonControlListPage } from "@/components/common-control-list-page";

export function FrameworkReleasePage({ releaseId }: { releaseId: string }) {
  const [release, setRelease] = useState<FrameworkRelease | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    getFrameworkRelease(releaseId, controller.signal).then(value => { if (!controller.signal.aborted) setRelease(value); })
      .catch(cause => { if (!controller.signal.aborted) setError(cause instanceof Error ? cause : new Error("카탈로그를 불러오지 못했습니다.")); });
    return () => controller.abort();
  }, [releaseId, attempt]);
  if (error) return <FrameworkError error={error} retry={() => { setError(null); setRelease(null); setAttempt(value => value + 1); }} />;
  if (!release) return <p role="status">프레임워크 카탈로그를 불러오는 중입니다.</p>;
  return <CommonControlListPage release={release} />;
}
