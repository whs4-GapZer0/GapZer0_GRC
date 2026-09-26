"use client";

import type { ReactNode } from "react";
import {
  currentUserEmail,
  currentUserInitial,
  currentUserName,
  type CurrentUser,
  useCurrentUser,
} from "@/components/current-user";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";

type CurrentUserProfileProps = {
  user: CurrentUser | null;
  children?: ReactNode;
};

export function CurrentUserProfile({ user, children }: CurrentUserProfileProps) {
  return (
    <div className="user-row">
      <Avatar className="user-avatar">
        <AvatarFallback className="bg-transparent text-inherit">{currentUserInitial(user)}</AvatarFallback>
      </Avatar>
      <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
        <p>{currentUserName(user)}</p>
        <span>{currentUserEmail(user)}</span>
      </div>
      {children}
    </div>
  );
}

export function CurrentUserProfileLoader({ children }: { children?: ReactNode }) {
  return <CurrentUserProfile user={useCurrentUser()}>{children}</CurrentUserProfile>;
}
