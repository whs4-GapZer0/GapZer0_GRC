import type { CSSProperties, ReactNode } from "react";
import {
  AlertTriangle,
  Bell,
  BookOpenCheck,
  Boxes,
  ClipboardCheck,
  FileCheck2,
  LayoutDashboard,
  MoreHorizontal,
  Search,
  Settings2,
  ShieldCheck,
  UsersRound,
} from "lucide-react";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { WorkspaceBreadcrumbName, WorkspaceSwitcher } from "@/components/workspace-switcher";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Kbd } from "@/components/ui/kbd";
import {
  Sidebar,
  SidebarContent,
  SidebarFooter,
  SidebarGroup,
  SidebarGroupContent,
  SidebarGroupLabel,
  SidebarHeader,
  SidebarInset,
  SidebarMenu,
  SidebarMenuButton,
  SidebarMenuItem,
  SidebarProvider,
  SidebarRail,
  SidebarSeparator,
  SidebarTrigger,
} from "@/components/ui/sidebar";

type AppShellProps = {
  children: ReactNode;
  current: "overview" | "common-controls" | "instances" | "evidence" | "improvements";
  title: string;
};

const programNavigation = [
  { id: "overview", href: "/", label: "운영 개요", icon: LayoutDashboard },
  { id: "common-controls", href: "/controls", label: "Common controls", icon: BookOpenCheck },
  { id: "instances", href: "/instances", label: "통제 인스턴스", icon: Boxes },
  { id: "evidence", href: "/evidence", label: "증적 관리", icon: FileCheck2 },
  { id: "improvements", href: "/improvements", label: "개선·예외", icon: AlertTriangle },
] as const;

const workspaceNavigation = [
  { label: "People & access", icon: UsersRound },
  { label: "Framework releases", icon: ClipboardCheck },
  { label: "Workspace settings", icon: Settings2 },
] as const;

export function AppShell({ children, current, title }: AppShellProps) {
  return (
    <SidebarProvider style={{ "--sidebar-width": "16.5rem", "--sidebar-width-icon": "4.4rem" } as CSSProperties}>
      <Sidebar collapsible="icon" className="border-r-0">
        <SidebarHeader className="gap-3 px-3 pb-2 pt-4">
          <div className="brand-lockup">
            <Avatar className="brand-image is-compact">
              <AvatarImage src="/favicon.svg" alt="" />
              <AvatarFallback className="bg-primary text-primary-foreground"><ShieldCheck aria-hidden="true" /></AvatarFallback>
            </Avatar>
            <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
              <strong>GapZer0</strong>
              <span>GRC OPERATIONS</span>
            </div>
          </div>
          <WorkspaceSwitcher />
        </SidebarHeader>
        <SidebarContent className="px-2">
          <SidebarGroup>
            <SidebarGroupLabel>PROGRAM</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {programNavigation.map((item) => {
                  const Icon = item.icon;
                  return (
                    <SidebarMenuItem key={item.id}>
                      <SidebarMenuButton asChild isActive={current === item.id} tooltip={item.label}>
                        <a href={item.href}>
                          <Icon aria-hidden="true" />
                          <span>{item.label}</span>
                        </a>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  );
                })}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
          <SidebarSeparator />
          <SidebarGroup>
            <SidebarGroupLabel>WORKSPACE</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {workspaceNavigation.map((item) => {
                  const Icon = item.icon;
                  return (
                    <SidebarMenuItem key={item.label}>
                      <SidebarMenuButton tooltip={item.label}>
                        <Icon aria-hidden="true" />
                        <span>{item.label}</span>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  );
                })}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>
        <SidebarFooter className="px-3 pb-4">
          <SidebarSeparator />
          <div className="user-row">
            <Avatar className="user-avatar">
              <AvatarFallback className="bg-transparent text-inherit">홍</AvatarFallback>
            </Avatar>
            <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
              <p>홍석현</p>
              <span>Workspace admin</span>
            </div>
            <MoreHorizontal className="size-4 text-white/35 group-data-[collapsible=icon]:hidden" />
          </div>
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>
      <SidebarInset>
        <header className="topbar">
          <div className="topbar-context">
            <SidebarTrigger className="md:hidden" aria-label="탐색 메뉴 열기" />
            <Breadcrumb>
              <BreadcrumbList>
                <BreadcrumbItem><WorkspaceBreadcrumbName /></BreadcrumbItem>
                <BreadcrumbSeparator />
                <BreadcrumbItem>
                  <BreadcrumbPage>{title}</BreadcrumbPage>
                </BreadcrumbItem>
              </BreadcrumbList>
            </Breadcrumb>
          </div>
          <div className="topbar-actions">
            <Button type="button" variant="outline" size="sm" className="search-button" aria-label="전체 검색">
              <Search aria-hidden="true" />
              <span className="hidden sm:inline">Search controls, evidence, people</span>
              <Kbd>⌘ K</Kbd>
            </Button>
            <Button type="button" variant="outline" size="icon" className="icon-button" aria-label="알림">
              <Bell aria-hidden="true" />
              <span aria-hidden="true" />
            </Button>
          </div>
        </header>
        <main className="dashboard-shell">{children}</main>
      </SidebarInset>
    </SidebarProvider>
  );
}
