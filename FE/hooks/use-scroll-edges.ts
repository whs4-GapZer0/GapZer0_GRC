"use client";

import { useEffect, type RefObject } from "react";

/**
 * Marks a sideways-scrolling element with data-more-start / data-more-end while there is hidden content on
 * that side, so CSS can fade the edge (`.tab-rail` in globals.css). Writes attributes only; no re-render.
 */
export function useScrollEdges(ref: RefObject<HTMLElement | null>) {
  useEffect(() => {
    const element = ref.current;
    if (!element) return;
    const update = () => {
      const max = element.scrollWidth - element.clientWidth;
      element.dataset.moreStart = String(max > 1 && element.scrollLeft > 1);
      element.dataset.moreEnd = String(max > 1 && element.scrollLeft < max - 1);
    };
    update();
    element.addEventListener("scroll", update, { passive: true });
    const observer = new ResizeObserver(update);
    observer.observe(element);
    return () => { element.removeEventListener("scroll", update); observer.disconnect(); };
  }, [ref]);
}
