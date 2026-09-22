import Link from "next/link";
import type { ReactNode } from "react";
import { Bell, Boxes, FileCheck2, LayoutDashboard, Search, ShieldCheck, TriangleAlert } from "lucide-react";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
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
  current: "overview" | "instances" | "evidence" | "improvements";
  title: string;
};

const navigation = [
  { id: "overview", href: "/", label: "운영 개요", icon: LayoutDashboard },
  { id: "instances", href: "/instances", label: "인스턴스", icon: Boxes },
  { id: "evidence", href: "/evidence", label: "증적 관리", icon: FileCheck2 },
  { id: "improvements", href: "/improvements", label: "개선·예외", icon: TriangleAlert },
] as const;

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

export function AppShell({ children, current, title }: AppShellProps) {
  return (
    <SidebarProvider>
      <Sidebar collapsible="icon">
        <SidebarHeader>
          <div className="brand-lockup">
            <Avatar className="brand-image is-compact">
              <AvatarImage src="/favicon.svg" alt="" />
              <AvatarFallback className="bg-primary text-primary-foreground"><ShieldCheck aria-hidden="true" /></AvatarFallback>
            </Avatar>
            <div>
              <strong>GapZer0</strong>
              <span>GRC OPERATIONS</span>
            </div>
          </div>
          <div className="workspace-switcher group-data-[collapsible=icon]:hidden">
            <Avatar size="sm" className="workspace-avatar rounded-md">
              <WorkspaceMark />
            </Avatar>
            <span className="min-w-0 flex-1 text-left">
              <strong>GapZer0 Demo</strong>
              <small>Primary workspace</small>
            </span>
          </div>
        </SidebarHeader>
        <SidebarContent>
          <SidebarGroup>
            <SidebarGroupLabel>GRC 운영</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {navigation.map((item) => {
                  const Icon = item.icon;
                  return (
                    <SidebarMenuItem key={item.id}>
                      <SidebarMenuButton asChild isActive={current === item.id} tooltip={item.label}>
                        <Link href={item.href} prefetch={false}>
                          <Icon aria-hidden="true" />
                          <span>{item.label}</span>
                        </Link>
                      </SidebarMenuButton>
                    </SidebarMenuItem>
                  );
                })}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>
        <SidebarFooter>
          <SidebarSeparator />
          <div className="user-row">
            <Avatar className="user-avatar">
              <AvatarFallback>EU</AvatarFallback>
            </Avatar>
            <div>
              <p>육은서</p>
              <span>Workspace admin</span>
            </div>
          </div>
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>
      <SidebarInset>
        <header className="topbar">
          <div className="topbar-context">
            <SidebarTrigger aria-label="탐색 메뉴 열기" />
            <Breadcrumb>
              <BreadcrumbList>
                <BreadcrumbItem>GapZer0 GRC</BreadcrumbItem>
                <BreadcrumbSeparator />
                <BreadcrumbItem>
                  <BreadcrumbPage>{title}</BreadcrumbPage>
                </BreadcrumbItem>
              </BreadcrumbList>
            </Breadcrumb>
          </div>
          <div className="topbar-actions">
            <Button type="button" variant="outline" className="search-button" aria-label="전체 검색">
              <Search aria-hidden="true" />
              무엇이든 검색
              <kbd>⌘ K</kbd>
            </Button>
            <Button type="button" variant="outline" size="icon" aria-label="알림">
              <Bell aria-hidden="true" />
            </Button>
          </div>
        </header>
        <main className="dashboard-shell">{children}</main>
      </SidebarInset>
    </SidebarProvider>
  );
}
