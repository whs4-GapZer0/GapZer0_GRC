"use client";

import { useEffect, useState, type CSSProperties, type ReactNode } from "react";
import { frameworkCatalog, frameworkStats } from "@/lib/framework-catalog";
import { getGreetingForHour } from "@/lib/greeting";
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  Bell,
  BookOpenCheck,
  Bot,
  Boxes,
  Check,
  CheckCircle2,
  ChevronRight,
  CircleAlert,
  CloudCog,
  FileCheck2,
  FileClock,
  LayoutDashboard,
  Link2,
  MoreHorizontal,
  Search,
  ShieldCheck,
  Sparkles,
  type LucideIcon,
} from "lucide-react";

import { BrandMark } from "@/components/brand-mark";
import {
  Avatar,
  AvatarFallback,
} from "@/components/ui/avatar";
import {
  currentUserName,
  type CurrentUser,
  useCurrentUser,
} from "@/components/current-user";
import { CurrentUserProfile } from "@/components/current-user-profile";
import {
  Badge,
} from "@/components/ui/badge";
import {
  Breadcrumb,
  BreadcrumbItem,
  BreadcrumbList,
  BreadcrumbPage,
  BreadcrumbSeparator,
} from "@/components/ui/breadcrumb";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { WorkspaceBreadcrumbName, WorkspaceSwitcher } from "@/components/workspace-switcher";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import { Kbd } from "@/components/ui/kbd";
import { Progress } from "@/components/ui/progress";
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
  SidebarTrigger,
} from "@/components/ui/sidebar";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
import {
  Tooltip,
  TooltipContent,
  TooltipProvider,
  TooltipTrigger,
} from "@/components/ui/tooltip";

type NavigationItem = {
  label: string;
  icon: LucideIcon;
  href?: string;
  active?: boolean;
};

type MetricTone = "teal" | "lime" | "charcoal" | "amber";

type HealthMetric = {
  label: string;
  value: string;
  detail: string;
  icon: LucideIcon;
  tone: MetricTone;
};

type SecurityDomain = {
  name: string;
  controls: number;
  readiness: number;
  sprint: 1 | 2;
};

type AttentionTone = "critical" | "warning" | "neutral";

type AttentionItem = {
  title: string;
  meta: string;
  tone: AttentionTone;
};

type ActionTone = "teal" | "amber" | "red" | "slate";

type ActionItem = {
  type: string;
  target: string;
  owner: string;
  due: string;
  status: string;
  tone: ActionTone;
};

type AutomationState = "Synced" | "Running" | "Ready";

type AutomationItem = {
  label: string;
  source: string;
  state: AutomationState;
  icon: LucideIcon;
};

type FrameworkClass = {
  label: string;
  count: number;
  percentage: number;
  tone: "common" | "enhancement" | "local";
};

const primaryNav: NavigationItem[] = [
  { label: "운영 개요", icon: LayoutDashboard, href: "/", active: true },
  { label: "프레임워크 항목", icon: BookOpenCheck, href: "/controls" },
  { label: "통제 항목", icon: Boxes, href: "/instances" },
  { label: "증적 관리", icon: FileCheck2, href: "/evidence" },
  { label: "개선·예외", icon: AlertTriangle, href: "/improvements" },
];

const healthMetrics: HealthMetric[] = [
  { label: "Automated tests", value: "32 / 35", detail: "3 need attention", icon: CloudCog, tone: "teal" },
  { label: "Evidence coverage", value: "86%", detail: "+7% this sprint", icon: FileCheck2, tone: "lime" },
  { label: "Active instances", value: "21", detail: "3 in preparation", icon: Boxes, tone: "charcoal" },
  { label: "Due this week", value: "4", detail: "1 approval blocked", icon: FileClock, tone: "amber" },
];

const domainReadiness: Omit<SecurityDomain, "controls">[] = [
  { name: "Governance", readiness: 86, sprint: 1 },
  { name: "Asset management", readiness: 74, sprint: 1 },
  { name: "Identity and access management", readiness: 81, sprint: 1 },
  { name: "Legal and compliance", readiness: 72, sprint: 1 },
  { name: "Human resource security", readiness: 68, sprint: 1 },
  { name: "Secure configuration", readiness: 77, sprint: 1 },
  { name: "Application security", readiness: 61, sprint: 1 },
  { name: "System and network security", readiness: 70, sprint: 1 },
  { name: "Continuity", readiness: 58, sprint: 2 },
  { name: "Information protection", readiness: 65, sprint: 2 },
  { name: "Information security assurance", readiness: 73, sprint: 2 },
  { name: "Information security event management", readiness: 54, sprint: 2 },
  { name: "Physical security", readiness: 63, sprint: 2 },
  { name: "Supplier relationships security", readiness: 49, sprint: 2 },
  { name: "Threat and vulnerability management", readiness: 69, sprint: 2 },
];

const domains: SecurityDomain[] = domainReadiness.map((domain) => ({
  ...domain,
  controls: frameworkCatalog.filter((control) => control.domain === domain.name).length,
}));

const attentionItems: AttentionItem[] = [
  { title: "네트워크 접근 예외가 곧 만료됩니다", meta: "정세영 · 9월 27일", tone: "critical" },
  { title: "MFA 정책 운영기록 검토가 필요합니다", meta: "육은서 · 9월 24일", tone: "warning" },
  { title: "백업 복구시험 증적이 제출되지 않았습니다", meta: "이재윤 · 9월 29일", tone: "neutral" },
];

const actionItems: ActionItem[] = [
  { type: "Evidence review", target: "MFA 정책 운영기록", owner: "육은서", due: "9/24", status: "검토 대기", tone: "teal" },
  { type: "Remediation", target: "SDLC 보안 검토표", owner: "두경은", due: "9/26", status: "진행 중", tone: "amber" },
  { type: "Exception", target: "네트워크 접근 예외", owner: "정세영", due: "9/27", status: "승인 필요", tone: "red" },
  { type: "Evidence request", target: "백업 복구시험 결과", owner: "이재윤", due: "9/29", status: "미제출", tone: "slate" },
];

const automationItems: AutomationItem[] = [
  { label: "Cloud configuration scan", source: "AWS workspace", state: "Synced", icon: CloudCog },
  { label: "Policy evidence check", source: "Google Drive", state: "Running", icon: FileCheck2 },
  { label: "Access review mapping", source: "Workspace members", state: "Ready", icon: Link2 },
];

const frameworkClasses: FrameworkClass[] = (
  ["Common", "Enhancement", "Local"] as const
).map((label) => ({
  label,
  count: frameworkStats.classes[label],
  percentage: Number(((frameworkStats.classes[label] / frameworkStats.total) * 100).toFixed(1)),
  tone: label.toLowerCase() as FrameworkClass["tone"],
}));

function SectionHeading({
  eyebrow,
  title,
  action,
}: {
  eyebrow: string;
  title: string;
  action?: ReactNode;
}) {
  return (
    <div className="panel-heading">
      <div>
        <p className="panel-kicker">{eyebrow}</p>
        <h2>{title}</h2>
      </div>
      {action}
    </div>
  );
}

function DashboardSidebar({ user }: { user: CurrentUser | null }) {
  return (
    <Sidebar collapsible="icon" className="border-r-0">
      <SidebarHeader className="gap-3 px-3 pb-2 pt-4">
        <div className="brand-lockup">
          <BrandMark compact />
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
              {primaryNav.map((item) => (
                <SidebarMenuItem key={item.label}>
                  <SidebarMenuButton asChild isActive={item.active} tooltip={item.label}>
                    <a href={item.href ?? "#"}><item.icon /><span>{item.label}</span></a>
                  </SidebarMenuButton>
                </SidebarMenuItem>
              ))}
            </SidebarMenu>
          </SidebarGroupContent>
        </SidebarGroup>
      </SidebarContent>

      <SidebarFooter className="px-3 pb-4">
        <CurrentUserProfile user={user} />
      </SidebarFooter>
      <SidebarRail />
    </Sidebar>
  );
}

function Topbar() {
  return (
    <header className="topbar">
      <div className="topbar-context">
        <SidebarTrigger className="md:hidden" />
        <Breadcrumb>
          <BreadcrumbList>
            <BreadcrumbItem>
              <WorkspaceBreadcrumbName />
            </BreadcrumbItem>
            <BreadcrumbSeparator />
            <BreadcrumbItem>
              <BreadcrumbPage>Overview</BreadcrumbPage>
            </BreadcrumbItem>
          </BreadcrumbList>
        </Breadcrumb>
      </div>
      <div className="topbar-actions">
        <Button variant="outline" size="sm" className="search-button">
          <Search />
          <span className="hidden sm:inline">Search controls, evidence, people</span>
          <Kbd>⌘ K</Kbd>
        </Button>
        <Tooltip>
          <TooltipTrigger asChild>
            <Button variant="outline" size="icon" className="icon-button" aria-label="알림">
              <Bell />
              <span className="notification-dot" aria-hidden="true" />
            </Button>
          </TooltipTrigger>
          <TooltipContent>확인이 필요한 알림 1건</TooltipContent>
        </Tooltip>
      </div>
    </header>
  );
}

function FrameworkReadinessCard() {
  return (
    <Card className="readiness-card gap-0 py-0">
      <div className="readiness-topline">
        <div>
          <span className="inverted-kicker">FRAMEWORK READINESS</span>
          <h2>GapZer0 Framework v0.1</h2>
        </div>
        <Badge variant="outline" className="draft-badge">Draft release</Badge>
      </div>
      <div className="readiness-main">
        <div className="readiness-score">
          <strong>78%</strong>
          <span>ready</span>
        </div>
        <div className="readiness-progress">
          <div><span>94 controls ready</span><span>{frameworkStats.total} total</span></div>
          <Progress value={78} aria-label="Framework readiness 78%" />
          <p><strong>+4.2%</strong> since the last workspace review</p>
        </div>
      </div>
      <div className="readiness-footer">
        <div><CheckCircle2 /><span><strong>71%</strong> operating</span></div>
        <div><CircleAlert /><span><strong>7%</strong> not met</span></div>
        <div><BookOpenCheck /><span><strong>{frameworkStats.domains.length}</strong> security domains</span></div>
        <Button variant="link" size="sm" type="button">View framework <ArrowRight /></Button>
      </div>
    </Card>
  );
}

function AttentionCard() {
  return (
    <Card className="panel attention-panel gap-0 py-0">
      <SectionHeading
        eyebrow="NEEDS ATTENTION"
        title="우선 조치 4건"
        action={<Button variant="link" size="sm" type="button" className="text-link">View all <ArrowUpRight /></Button>}
      />
      <div className="attention-list">
        {attentionItems.map((item) => (
          <Button className="attention-item" key={item.title} type="button" variant="ghost">
            <span className={"attention-indicator " + item.tone}><CircleAlert /></span>
            <span>
              <strong>{item.title}</strong>
              <small>{item.meta}</small>
            </span>
            <ChevronRight />
          </Button>
        ))}
      </div>
      <div className="attention-footer">
        <span><Check />이번 주 완료 6건</span>
        <span>다음 검토 9월 29일</span>
      </div>
    </Card>
  );
}

function HealthMetrics() {
  return (
    <section className="section-block" aria-labelledby="monitoring-title">
      <div className="section-title-row">
        <div>
          <p className="eyebrow">CONTINUOUS MONITORING</p>
          <h2 id="monitoring-title">Workspace health</h2>
        </div>
        <Badge variant="outline" className="system-state"><i />All core systems operational</Badge>
      </div>
      <div className="health-grid">
        {healthMetrics.map((metric) => (
          <Card className="health-card gap-0 py-0 shadow-none" key={metric.label}>
            <span className={"metric-icon metric-" + metric.tone}><metric.icon /></span>
            <div>
              <span>{metric.label}</span>
              <strong>{metric.value}</strong>
              <small>{metric.detail}</small>
            </div>
            <ChevronRight />
          </Card>
        ))}
      </div>
    </section>
  );
}

function DomainReadinessCard() {
  return (
    <Card className="panel domain-panel gap-0 py-0">
      <SectionHeading
        eyebrow="DOMAIN READINESS"
        title="Security domain coverage"
        action={
          <div className="domain-legend" aria-label="Sprint 구분">
            <Badge variant="outline"><i className="sprint-one" />Sprint 1</Badge>
            <Badge variant="outline"><i className="sprint-two" />Next</Badge>
          </div>
        }
      />
      <div className="domain-summary">
        <span>1차 Sprint <strong>5 / 8</strong> 완료</span>
        <Progress value={62.5} aria-label="Sprint 1 completion 62.5%" />
        <small>9월 29일까지 상위 8개 도메인 우선 적용</small>
      </div>
      <div className="domain-list">
        {domains.map((domain) => (
          <div className="domain-row" key={domain.name}>
            <span className={"sprint-marker sprint-" + domain.sprint} aria-hidden="true" />
            <div className="domain-name">
              <strong>{domain.name}</strong>
              <span>{domain.controls} controls</span>
            </div>
            <Progress
              className="domain-progress"
              value={domain.readiness}
              aria-label={domain.name + " 준비도 " + domain.readiness + "%"}
            />
            <strong className="domain-value">{domain.readiness}%</strong>
          </div>
        ))}
      </div>
    </Card>
  );
}

function AutomationCard() {
  return (
    <Card className="panel automation-panel gap-0 py-0">
      <SectionHeading
        eyebrow="AI-ASSISTED OPERATIONS"
        title="Evidence automation"
        action={<Badge className="ai-chip"><Bot />AI active</Badge>}
      />
      <p className="panel-description">반복 증적 수집과 매핑 상태를 한곳에서 확인합니다.</p>
      <div className="automation-list">
        {automationItems.map((item) => (
          <div className="automation-item" key={item.label}>
            <span className="automation-icon"><item.icon /></span>
            <div><strong>{item.label}</strong><span>{item.source}</span></div>
            <Badge variant="outline" className={"automation-state state-" + item.state.toLowerCase()}>{item.state}</Badge>
          </div>
        ))}
      </div>
      <Button className="secondary-action" variant="outline" type="button">Review automations <ArrowRight /></Button>
    </Card>
  );
}

function FrameworkCompositionCard() {
  return (
    <Card className="panel release-panel gap-0 py-0">
      <SectionHeading
        eyebrow="CONTROL CATALOG"
        title="Framework composition"
        action={<Badge variant="outline" className="release-count">{frameworkStats.total} controls</Badge>}
      />
      <div className="class-breakdown" aria-label={frameworkClasses.map((item) => `${item.label} ${item.count}`).join(", ")}>
        {frameworkClasses.map((item) => (
          <div className="class-breakdown-item" key={item.label}>
            <div>
              <Badge variant="outline" className={"class-label class-" + item.tone}>{item.label}</Badge>
              <strong>{item.count}</strong>
            </div>
            <Progress
              className={"class-progress class-" + item.tone}
              value={item.percentage}
              aria-label={item.label + " controls " + item.count}
            />
          </div>
        ))}
      </div>
      <div className="release-note">
        <ShieldCheck />
        <p><strong>Control ID 확정 전</strong><span>병합·분할 검토 후 영향받는 Instance를 표시합니다.</span></p>
      </div>
    </Card>
  );
}

function TaskQueueCard() {
  return (
    <Card className="panel action-panel gap-0 py-0">
      <SectionHeading
        eyebrow="TASK FORECAST"
        title="이번 주 작업 큐"
        action={<Button variant="link" size="sm" type="button" className="text-link">Open task center <ArrowUpRight /></Button>}
      />
      <Table>
        <TableHeader>
          <TableRow className="hover:bg-transparent">
            <TableHead>Task</TableHead>
            <TableHead>Owner</TableHead>
            <TableHead>Due</TableHead>
            <TableHead>Workspace</TableHead>
            <TableHead className="text-right">Status</TableHead>
            <TableHead><span className="sr-only">Actions</span></TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {actionItems.map((item) => (
            <TableRow key={item.target}>
              <TableCell>
                <Badge variant="ghost" className="action-type">{item.type}</Badge>
                <strong className="action-target">{item.target}</strong>
              </TableCell>
              <TableCell>
                <span className="owner-cell">
                  <Avatar size="sm" className="owner-avatar">
                    <AvatarFallback>{item.owner[0]}</AvatarFallback>
                  </Avatar>
                  {item.owner}
                </span>
              </TableCell>
              <TableCell>{item.due}</TableCell>
              <TableCell><Badge variant="outline" className="workspace-cell">GapZer0 Demo</Badge></TableCell>
              <TableCell className="text-right">
                <Badge variant="outline" className={"status-label status-" + item.tone}>{item.status}</Badge>
              </TableCell>
              <TableCell>
                <DropdownMenu>
                  <DropdownMenuTrigger asChild>
                    <Button variant="ghost" size="icon-sm" aria-label={item.target + " 작업 메뉴"}>
                      <MoreHorizontal />
                    </Button>
                  </DropdownMenuTrigger>
                  <DropdownMenuContent align="end">
                    <DropdownMenuItem>작업 열기</DropdownMenuItem>
                    <DropdownMenuItem>소유자 변경</DropdownMenuItem>
                  </DropdownMenuContent>
                </DropdownMenu>
              </TableCell>
            </TableRow>
          ))}
        </TableBody>
      </Table>
    </Card>
  );
}

export default function Home() {
  const user = useCurrentUser();
  const [greeting, setGreeting] = useState("Good evening");
  const sidebarStyles = {
    "--sidebar-width": "16.5rem",
    "--sidebar-width-icon": "4.4rem",
  } as CSSProperties;

  useEffect(() => {
    const updateGreeting = () => setGreeting(getGreetingForHour(new Date().getHours()));

    updateGreeting();
    const intervalId = window.setInterval(updateGreeting, 60_000);
    return () => window.clearInterval(intervalId);
  }, []);

  return (
    <TooltipProvider>
      <SidebarProvider style={sidebarStyles}>
        <DashboardSidebar user={user} />
        <SidebarInset>
          <Topbar />

          <main className="dashboard-shell">
            <section className="page-heading" aria-labelledby="page-title">
              <div>
                <p className="eyebrow">GRC & WORKSPACE OPERATIONS</p>
                <h1 id="page-title">{greeting}, {currentUserName(user)}님</h1>
                <p>오늘의 준수 준비도와 우선 조치가 필요한 항목을 확인하세요.</p>
              </div>
              <div className="heading-actions">
                <span>Last synced 2026. 09. 22 · 21:40</span>
                <Button className="primary-button" type="button"><Sparkles />AI summary</Button>
              </div>
            </section>

            <section className="overview-grid" aria-label="프로그램 개요">
              <FrameworkReadinessCard />
              <AttentionCard />
            </section>

            <HealthMetrics />

            <section className="details-grid">
              <DomainReadinessCard />
              <div className="side-stack">
                <AutomationCard />
                <FrameworkCompositionCard />
              </div>
            </section>

            <TaskQueueCard />

          </main>
        </SidebarInset>
      </SidebarProvider>
    </TooltipProvider>
  );
}
