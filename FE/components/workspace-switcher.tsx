"use client";

import * as React from "react";
import { Check, ChevronsUpDown } from "lucide-react";

import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";

type Workspace = {
  id: string;
  name: string;
  description: string;
};

const WORKSPACES: Workspace[] = [
  { id: "gapzero-demo", name: "GapZer0 Demo", description: "Primary workspace" },
  { id: "headquarters-grc", name: "본사 GRC 운영", description: "Enterprise workspace" },
  { id: "cloud-platform", name: "클라우드 플랫폼", description: "Service workspace" },
];

const DEFAULT_WORKSPACE = WORKSPACES[0];
const STORAGE_KEY = "gapzero-active-workspace";
const CHANGE_EVENT = "gapzero-workspace-change";

function WorkspaceMark() {
  return (
    <span className="workspace-mark" aria-hidden="true">
      <svg viewBox="0 0 42 42">
        <path d="M21 4 34 9v10c0 8.4-5.2 15.4-13 19-7.8-3.6-13-10.6-13-19V9l13-5Z" fill="#7FB94D" />
        <path d="M21 4 34 9v10c0 8.4-5.2 15.4-13 19-7.8-3.6-13-10.6-13-19V4Z" fill="#31B59F" />
        <path d="M4.5 13.5c7.4 1.2 14.5-.4 21.4-6.5" fill="none" stroke="#fff" strokeLinecap="round" strokeWidth="2.7" />
      </svg>
    </span>
  );
}

function getWorkspace(id: string | null) {
  return WORKSPACES.find((workspace) => workspace.id === id) ?? DEFAULT_WORKSPACE;
}

function useActiveWorkspace() {
  const [workspace, setWorkspace] = React.useState(DEFAULT_WORKSPACE);

  React.useEffect(() => {
    const syncWorkspace = () => setWorkspace(getWorkspace(window.localStorage.getItem(STORAGE_KEY)));

    syncWorkspace();
    window.addEventListener("storage", syncWorkspace);
    window.addEventListener(CHANGE_EVENT, syncWorkspace);

    return () => {
      window.removeEventListener("storage", syncWorkspace);
      window.removeEventListener(CHANGE_EVENT, syncWorkspace);
    };
  }, []);

  const selectWorkspace = React.useCallback((workspaceId: string) => {
    window.localStorage.setItem(STORAGE_KEY, workspaceId);
    setWorkspace(getWorkspace(workspaceId));
    window.dispatchEvent(new Event(CHANGE_EVENT));
  }, []);

  return { workspace, selectWorkspace };
}

export function WorkspaceSwitcher() {
  const { workspace, selectWorkspace } = useActiveWorkspace();

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button
          type="button"
          variant="ghost"
          className="workspace-switcher group-data-[collapsible=icon]:hidden"
          aria-label={`워크스페이스 전환: ${workspace.name}`}
        >
          <Avatar size="sm" className="workspace-avatar rounded-md">
            <WorkspaceMark />
          </Avatar>
          <span className="min-w-0 flex-1 text-left">
            <strong>{workspace.name}</strong>
            <small>{workspace.description}</small>
          </span>
          <ChevronsUpDown className="workspace-switcher-icon" aria-hidden="true" />
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="start" side="bottom" className="workspace-menu">
        <DropdownMenuLabel>워크스페이스 전환</DropdownMenuLabel>
        <DropdownMenuSeparator />
        {WORKSPACES.map((option) => {
          const isActive = option.id === workspace.id;

          return (
            <DropdownMenuItem
              key={option.id}
              className={isActive ? "workspace-option is-active" : "workspace-option"}
              onSelect={() => selectWorkspace(option.id)}
            >
              <Avatar size="sm" className="workspace-avatar rounded-md">
                <WorkspaceMark />
              </Avatar>
              <span className="min-w-0 flex-1">
                <strong>{option.name}</strong>
                <small>{option.description}</small>
              </span>
              {isActive ? <Check className="size-4 text-primary" aria-label="선택됨" /> : null}
            </DropdownMenuItem>
          );
        })}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

export function WorkspaceBreadcrumbName() {
  const { workspace } = useActiveWorkspace();

  return <>{workspace.name}</>;
}
