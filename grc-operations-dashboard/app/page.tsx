"use client";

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
  ChevronDown,
  ChevronRight,
  CircleAlert,
  ClipboardCheck,
  CloudCog,
  FileCheck2,
  FileClock,
  LayoutDashboard,
  LifeBuoy,
  Link2,
  MoreHorizontal,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  UsersRound,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/components/ui/table";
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

const primaryNav = [
  { label: "Overview", icon: LayoutDashboard, active: true },
  { label: "Common controls", icon: BookOpenCheck },
  { label: "Control instances", icon: Boxes },
  { label: "Evidence", icon: FileCheck2 },
  { label: "Risks & exceptions", icon: AlertTriangle },
];

const workspaceNav = [
  { label: "People & access", icon: UsersRound },
  { label: "Framework releases", icon: ClipboardCheck },
  { label: "Workspace settings", icon: Settings2 },
];

const healthMetrics = [
  { label: "Automated tests", value: "32 / 35", detail: "3 need attention", icon: CloudCog, tone: "teal" },
  { label: "Evidence coverage", value: "86%", detail: "+7% this sprint", icon: FileCheck2, tone: "lime" },
  { label: "Active instances", value: "21", detail: "3 in preparation", icon: Boxes, tone: "charcoal" },
  { label: "Due this week", value: "4", detail: "1 approval blocked", icon: FileClock, tone: "amber" },
];

const domains = [
  { name: "Governance", controls: 17, readiness: 86, sprint: 1 },
  { name: "Asset management", controls: 9, readiness: 74, sprint: 1 },
  { name: "Identity & access", controls: 6, readiness: 81, sprint: 1 },
  { name: "Legal & compliance", controls: 10, readiness: 72, sprint: 1 },
  { name: "Human resource", controls: 3, readiness: 68, sprint: 1 },
  { name: "Secure configuration", controls: 2, readiness: 77, sprint: 1 },
  { name: "Application security", controls: 1, readiness: 61, sprint: 1 },
  { name: "System & network", controls: 1, readiness: 70, sprint: 1 },
  { name: "Continuity", controls: 11, readiness: 58, sprint: 2 },
  { name: "Information protection", controls: 6, readiness: 65, sprint: 2 },
  { name: "Security assurance", controls: 5, readiness: 73, sprint: 2 },
  { name: "Security event mgmt.", controls: 22, readiness: 54, sprint: 2 },
  { name: "Physical security", controls: 4, readiness: 63, sprint: 2 },
  { name: "Supplier security", controls: 14, readiness: 49, sprint: 2 },
  { name: "Threat & vulnerability", controls: 10, readiness: 69, sprint: 2 },
];

const attentionItems = [
  { title: "네트워크 접근 예외가 곧 만료됩니다", meta: "정세영 · 9월 27일", tone: "critical" },
  { title: "MFA 정책 운영기록 검토가 필요합니다", meta: "육은서 · 9월 24일", tone: "warning" },
  { title: "백업 복구시험 증적이 제출되지 않았습니다", meta: "이재윤 · 9월 29일", tone: "neutral" },
];

const actionItems = [
  { type: "Evidence review", target: "MFA 정책 운영기록", owner: "육은서", due: "9/24", status: "검토 대기", tone: "teal" },
  { type: "Remediation", target: "SDLC 보안 검토표", owner: "두경은", due: "9/26", status: "진행 중", tone: "amber" },
  { type: "Exception", target: "네트워크 접근 예외", owner: "정세영", due: "9/27", status: "승인 필요", tone: "red" },
  { type: "Evidence request", target: "백업 복구시험 결과", owner: "이재윤", due: "9/29", status: "미제출", tone: "slate" },
];

const automationItems = [
  { label: "Cloud configuration scan", source: "AWS workspace", state: "Synced", icon: CloudCog },
  { label: "Policy evidence check", source: "Google Drive", state: "Running", icon: FileCheck2 },
  { label: "Access review mapping", source: "Workspace members", state: "Ready", icon: Link2 },
];

function BrandMark({ compact = false }: { compact?: boolean }) {
  return (
    <span className={compact ? "brand-symbol is-compact" : "brand-symbol"} aria-hidden="true">
      <svg viewBox="0 0 42 42">
        <path d="M21 4 34 9v10c0 8.4-5.2 15.4-13 19-7.8-3.6-13-10.6-13-19V9l13-5Z" fill="#7FB94D" />
        <path d="M21 4 34 9v10c0 8.4-5.2 15.4-13 19V4Z" fill="#31B59F" />
        <path d="M4.5 13.5c7.4 1.2 14.5-.4 21.4-6.5" fill="none" stroke="#fff" strokeLinecap="round" strokeWidth="2.7" />
      </svg>
    </span>
  );
}

function SectionHeading({ eyebrow, title, action }: { eyebrow: string; title: string; action?: React.ReactNode }) {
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

export default function Home() {
  return (
    <SidebarProvider
      style={{
        "--sidebar-width": "16.5rem",
        "--sidebar-width-icon": "4.4rem",
      } as React.CSSProperties}
    >
      <Sidebar collapsible="icon" className="border-r-0">
        <SidebarHeader className="gap-3 px-3 pb-2 pt-4">
          <div className="brand-lockup">
            <BrandMark compact />
            <div className="min-w-0 flex-1 group-data-[collapsible=icon]:hidden">
              <strong>GapZer0</strong>
              <span>GRC OPERATIONS</span>
            </div>
          </div>
          <button className="workspace-switcher group-data-[collapsible=icon]:hidden" type="button" aria-label="워크스페이스 선택">
            <span className="workspace-avatar">GZ</span>
            <span className="min-w-0 flex-1 text-left">
              <strong>GapZer0 Demo</strong>
              <small>Primary workspace</small>
            </span>
            <ChevronDown className="size-4 text-white/45" />
          </button>
        </SidebarHeader>

        <SidebarContent className="px-2">
          <SidebarGroup>
            <SidebarGroupLabel>PROGRAM</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {primaryNav.map((item) => (
                  <SidebarMenuItem key={item.label}>
                    <SidebarMenuButton isActive={item.active} tooltip={item.label}>
                      <item.icon />
                      <span>{item.label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>

          <SidebarSeparator />

          <SidebarGroup>
            <SidebarGroupLabel>WORKSPACE</SidebarGroupLabel>
            <SidebarGroupContent>
              <SidebarMenu>
                {workspaceNav.map((item) => (
                  <SidebarMenuItem key={item.label}>
                    <SidebarMenuButton tooltip={item.label}>
                      <item.icon />
                      <span>{item.label}</span>
                    </SidebarMenuButton>
                  </SidebarMenuItem>
                ))}
              </SidebarMenu>
            </SidebarGroupContent>
          </SidebarGroup>
        </SidebarContent>

        <SidebarFooter className="px-3 pb-4">
          <div className="support-card group-data-[collapsible=icon]:hidden">
            <LifeBuoy className="size-[1.1rem]" />
            <div>
              <strong>PoC onboarding</strong>
              <span>Setup is 64% complete</span>
            </div>
            <ArrowUpRight className="size-4" />
          </div>
          <div className="user-row">
            <span className="user-avatar">홍</span>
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
            <SidebarTrigger className="md:hidden" />
            <span>GapZer0 Demo</span>
            <ChevronRight />
            <strong>Overview</strong>
          </div>
          <div className="topbar-actions">
            <Button variant="outline" size="sm" className="search-button">
              <Search />
              <span className="hidden sm:inline">Search controls, evidence, people</span>
              <kbd>⌘ K</kbd>
            </Button>
            <button className="icon-button" type="button" aria-label="알림">
              <Bell />
              <span />
            </button>
            <span className="sample-badge">SAMPLE DATA</span>
          </div>
        </header>

        <main className="dashboard-shell">
          <section className="page-heading" aria-labelledby="page-title">
            <div>
              <p className="eyebrow">GRC & WORKSPACE OPERATIONS</p>
              <h1 id="page-title">Good evening, 홍석현님</h1>
              <p>오늘의 준수 준비도와 우선 조치가 필요한 항목을 확인하세요.</p>
            </div>
            <div className="heading-actions">
              <span>Last synced 2026. 09. 22 · 21:40</span>
              <Button className="primary-button"><Sparkles />AI summary</Button>
            </div>
          </section>

          <section className="overview-grid" aria-label="프로그램 개요">
            <article className="readiness-card">
              <div className="readiness-topline">
                <div>
                  <span className="inverted-kicker">FRAMEWORK READINESS</span>
                  <h2>GapZer0 Framework v0.1</h2>
                </div>
                <span className="draft-badge">Draft release</span>
              </div>
              <div className="readiness-main">
                <div className="readiness-score">
                  <strong>78%</strong>
                  <span>ready</span>
                </div>
                <div className="readiness-progress">
                  <div><span>94 controls ready</span><span>121 total</span></div>
                  <Progress value={78} />
                  <p><strong>+4.2%</strong> since the last workspace review</p>
                </div>
              </div>
              <div className="readiness-footer">
                <div><CheckCircle2 /><span><strong>71%</strong> operating</span></div>
                <div><CircleAlert /><span><strong>7%</strong> not met</span></div>
                <div><BookOpenCheck /><span><strong>15</strong> security domains</span></div>
                <button type="button">View framework <ArrowRight /></button>
              </div>
            </article>

            <article className="panel attention-panel">
              <SectionHeading
                eyebrow="NEEDS ATTENTION"
                title="우선 조치 4건"
                action={<button type="button" className="text-link">View all <ArrowUpRight /></button>}
              />
              <div className="attention-list">
                {attentionItems.map((item) => (
                  <button className="attention-item" key={item.title} type="button">
                    <span className={`attention-indicator ${item.tone}`}><CircleAlert /></span>
                    <span>
                      <strong>{item.title}</strong>
                      <small>{item.meta}</small>
                    </span>
                    <ChevronRight />
                  </button>
                ))}
              </div>
              <div className="attention-footer">
                <span><Check />이번 주 완료 6건</span>
                <span>다음 검토 9월 29일</span>
              </div>
            </article>
          </section>

          <section className="section-block" aria-labelledby="monitoring-title">
            <div className="section-title-row">
              <div>
                <p className="eyebrow">CONTINUOUS MONITORING</p>
                <h2 id="monitoring-title">Workspace health</h2>
              </div>
              <span className="system-state"><i />All core systems operational</span>
            </div>
            <div className="health-grid">
              {healthMetrics.map((metric) => (
                <article className="health-card" key={metric.label}>
                  <span className={`metric-icon metric-${metric.tone}`}><metric.icon /></span>
                  <div>
                    <span>{metric.label}</span>
                    <strong>{metric.value}</strong>
                    <small>{metric.detail}</small>
                  </div>
                  <ChevronRight />
                </article>
              ))}
            </div>
          </section>

          <section className="details-grid">
            <article className="panel domain-panel">
              <SectionHeading
                eyebrow="DOMAIN READINESS"
                title="Security domain coverage"
                action={
                  <div className="domain-legend" aria-label="Sprint 구분">
                    <span><i className="sprint-one" />Sprint 1</span>
                    <span><i className="sprint-two" />Next</span>
                  </div>
                }
              />
              <div className="domain-summary">
                <span>1차 Sprint <strong>5 / 8</strong> 완료</span>
                <Progress value={62.5} />
                <small>9월 29일까지 상위 8개 도메인 우선 적용</small>
              </div>
              <div className="domain-list">
                {domains.map((domain) => (
                  <div className="domain-row" key={domain.name}>
                    <span className={`sprint-marker sprint-${domain.sprint}`} aria-hidden="true" />
                    <div className="domain-name">
                      <strong>{domain.name}</strong>
                      <span>{domain.controls} controls</span>
                    </div>
                    <div className="domain-meter" aria-label={`${domain.name} 준비도 ${domain.readiness}%`}>
                      <span style={{ width: `${domain.readiness}%` }} />
                    </div>
                    <strong className="domain-value">{domain.readiness}%</strong>
                  </div>
                ))}
              </div>
            </article>

            <div className="side-stack">
              <article className="panel automation-panel">
                <SectionHeading
                  eyebrow="AI-ASSISTED OPERATIONS"
                  title="Evidence automation"
                  action={<span className="ai-chip"><Bot />AI active</span>}
                />
                <p className="panel-description">반복 증적 수집과 매핑 상태를 한곳에서 확인합니다.</p>
                <div className="automation-list">
                  {automationItems.map((item) => (
                    <div className="automation-item" key={item.label}>
                      <span className="automation-icon"><item.icon /></span>
                      <div><strong>{item.label}</strong><span>{item.source}</span></div>
                      <span className={`automation-state state-${item.state.toLowerCase()}`}>{item.state}</span>
                    </div>
                  ))}
                </div>
                <button className="secondary-action" type="button">Review automations <ArrowRight /></button>
              </article>

              <article className="panel release-panel">
                <SectionHeading eyebrow="CONTROL CATALOG" title="Framework composition" action={<span className="release-count">121 controls</span>} />
                <div className="class-bar" aria-label="Common 76, Enhancement 30, Local 15">
                  <span className="class-common" style={{ width: "62.8%" }} />
                  <span className="class-enhancement" style={{ width: "24.8%" }} />
                  <span className="class-local" style={{ width: "12.4%" }} />
                </div>
                <div className="class-legend">
                  <span><i className="class-common" />Common <strong>76</strong></span>
                  <span><i className="class-enhancement" />Enhancement <strong>30</strong></span>
                  <span><i className="class-local" />Local <strong>15</strong></span>
                </div>
                <div className="release-note">
                  <ShieldCheck />
                  <p><strong>Control ID 확정 전</strong><span>병합·분할 검토 후 영향받는 Instance를 표시합니다.</span></p>
                </div>
              </article>
            </div>
          </section>

          <section className="panel action-panel">
            <SectionHeading
              eyebrow="TASK FORECAST"
              title="이번 주 작업 큐"
              action={<button type="button" className="text-link">Open task center <ArrowUpRight /></button>}
            />
            <Table>
              <TableHeader>
                <TableRow className="hover:bg-transparent">
                  <TableHead>Task</TableHead>
                  <TableHead>Owner</TableHead>
                  <TableHead>Due</TableHead>
                  <TableHead>Workspace</TableHead>
                  <TableHead className="text-right">Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {actionItems.map((item) => (
                  <TableRow key={item.target}>
                    <TableCell>
                      <span className="action-type">{item.type}</span>
                      <strong className="action-target">{item.target}</strong>
                    </TableCell>
                    <TableCell><span className="owner-cell"><i>{item.owner[0]}</i>{item.owner}</span></TableCell>
                    <TableCell>{item.due}</TableCell>
                    <TableCell><span className="workspace-cell">GapZer0 Demo</span></TableCell>
                    <TableCell className="text-right"><span className={`status-label status-${item.tone}`}>{item.status}</span></TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </section>

          <footer className="dashboard-footer">
            <span>GapZer0 GRC workspace · UI draft</span>
            <span>UI values marked as sample data</span>
          </footer>
        </main>
      </SidebarInset>
    </SidebarProvider>
  );
}
