"use client";

import { cloneElement, useId, type ReactElement } from "react";
import { Label } from "@/components/ui/label";
import { cn } from "@/lib/utils";

/** A visible label associated with one Input, Textarea, or NativeSelect. */
export function FormField({ label, children, className, labelClassName }: {
  label: string;
  children: ReactElement<{ id?: string }>;
  className?: string;
  labelClassName?: string;
}) {
  const generatedId = useId();
  const id = children.props.id ?? generatedId;
  return <div className={cn("grid min-w-0 gap-2", className)}>
    <Label className={labelClassName} htmlFor={id}>{label}</Label>
    {cloneElement(children, { id })}
  </div>;
}
