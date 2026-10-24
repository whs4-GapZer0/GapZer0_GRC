import { Suspense, type CSSProperties, type ReactNode } from "react";
import {
  AlertTriangle,
  BookOpenCheck,
  Boxes,
  FileCheck2,
  LayoutDashboard,
  Network,
  PlugZap,
} from "lucide-react";

import { BrandMark } from "@/components/brand-mark";
import { BiseoNyang } from "@/components/buddy/biseo-nyang";
import { CurrentUserProfileLoader } from "@/components/current-user-profile";
import { NotificationMenu } from "@/components/notification-menu";
import { GlobalSearch } from "@/components/global-search";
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
  current: "overview" | "common-controls" | "instances" | "evidence" | "internal-management" | "improvements" | "connections";
  title: string;
};

const programNavigation = [
  { id: "overview", href: "/", label: "운영 개요", icon: LayoutDashboard },
  { id: "common-controls", href: "/controls", label: "프레임워크 항목", icon: BookOpenCheck },
  { id: "instances", href: "/instances", label: "통제 항목", icon: Boxes },
  { id: "evidence", href: "/evidence", label: "증적 관리", icon: FileCheck2 },
  { id: "internal-management", href: "/internal-management", label: "사내 관리", icon: Network },
  { id: "improvements", href: "/improvements", label: "개선·예외", icon: AlertTriangle },
] as const;

const settingsNavigation = [
  { id: "connections", href: "/connections", label: "연동 설정", icon: PlugZap },
] as const;

export function AppShell({ children, current, title }: AppShellProps) {
  return (
    <SidebarProvider style={{ "--sidebar-width": "16.5rem", "--sidebar-width-icon": "4.4rem" } as CSSProperties}>
      <Sidebar collapsible="icon" className="border-r-0">
        <SidebarHeader className="gap-3 px-3 pb-2 pt-4">
          <div className="brand-lockup">
            <BrandMark compact />
            <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
              <strong>GapZer0</strong>
              <span>GRC OPERATIONS</span>
            </div>
          </div>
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
          <SidebarGroup>
            <SidebarGroupLabel>SETTINGS</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {settingsNavigation.map((item) => {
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
        </SidebarContent>
        <SidebarFooter className="px-3 pb-4">
          <SidebarSeparator />
          <CurrentUserProfileLoader />
        </SidebarFooter>
        <SidebarRail />
      </Sidebar>
      <SidebarInset>
        <header className="topbar">
          <div className="topbar-context">
            <SidebarTrigger className="size-9 shrink-0 md:hidden" aria-label="탐색 메뉴 열기" />
            <Breadcrumb>
              <BreadcrumbList>
                <BreadcrumbItem>GapZer0</BreadcrumbItem>
                <BreadcrumbSeparator />
                <BreadcrumbItem>
                  <BreadcrumbPage>{title}</BreadcrumbPage>
                </BreadcrumbItem>
              </BreadcrumbList>
            </Breadcrumb>
          </div>
          <div className="topbar-actions">
            <GlobalSearch />
            <NotificationMenu />
            {/* 비서냥 lives here, next to the other always-there tools, so it never sits on top of page content. */}
            <span id="buddy-launcher-slot" className="buddy-slot" />
          </div>
        </header>
        <main className="dashboard-shell">{children}</main>
      </SidebarInset>
      <Suspense fallback={null}><BiseoNyang /></Suspense>
    </SidebarProvider>
  );
}
