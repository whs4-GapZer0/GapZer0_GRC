import Link from "next/link";
import type { ReactNode } from "react";
import { Bell, Boxes, FileCheck2, LayoutDashboard, Search, ShieldCheck, TriangleAlert } from "lucide-react";

import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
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

export function AppShell({ children, current, title }: AppShellProps) {
  return (
    <SidebarProvider>
      <Sidebar collapsible="icon">
        <SidebarHeader>
          <div className="brand-lockup">
            <Avatar className="brand-symbol rounded-lg">
              <AvatarImage src="/favicon.svg" alt="" />
              <AvatarFallback className="bg-primary text-primary-foreground"><ShieldCheck aria-hidden="true" /></AvatarFallback>
            </Avatar>
            <div>
              <strong>GapZer0 GRC</strong>
              <span>governance · risk · compliance</span>
            </div>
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
            <Badge variant="secondary" className="sample-badge">SAMPLE DATA</Badge>
          </div>
        </header>
        <main className="dashboard-shell">{children}</main>
      </SidebarInset>
    </SidebarProvider>
  );
}
