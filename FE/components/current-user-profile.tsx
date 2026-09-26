"use client";

import { MoreHorizontal } from "lucide-react";
import {
  currentUserEmail,
  currentUserInitial,
  currentUserName,
  type CurrentUser,
  useCurrentUser,
} from "@/components/current-user";
import { Avatar, AvatarFallback } from "@/components/ui/avatar";

export function CurrentUserProfile({ user }: { user: CurrentUser | null }) {
  return (
    <div className="user-row">
      <Avatar className="user-avatar">
        <AvatarFallback className="bg-transparent text-inherit">{currentUserInitial(user)}</AvatarFallback>
      </Avatar>
      <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
        <p>{currentUserName(user)}</p>
        <span>{currentUserEmail(user)}</span>
      </div>
      <MoreHorizontal className="size-4 text-white/35 group-data-[collapsible=icon]:hidden" />
    </div>
  );
}

export function CurrentUserProfileLoader() {
  return <CurrentUserProfile user={useCurrentUser()} />;
}
