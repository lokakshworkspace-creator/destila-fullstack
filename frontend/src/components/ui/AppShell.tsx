import { useState, type ReactNode } from "react";
import { NavLink } from "react-router-dom";
import {
  Activity,
  BellRing,
  Calendar,
  ChevronLeft,
  ChevronRight,
  ClipboardList,
  Factory,
  FlaskConical,
  History,
  Inbox,
  LayoutDashboard,
  Menu,
  PackageCheck,
  X,
} from "lucide-react";
import { DEFAULT_AS_OF, useDateFilters } from "../../context/DateFilterContext";

interface NavItem {
  label: string;
  to: string;
  icon: typeof LayoutDashboard;
  deferred?: boolean;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Overview", to: "/", icon: LayoutDashboard },
  { label: "Daily Readiness", to: "/daily", icon: Activity },
  { label: "Orders", to: "/orders", icon: ClipboardList },
  { label: "Procurement", to: "/procurement", icon: PackageCheck },
  { label: "Chase List", to: "/chase", icon: BellRing },
  { label: "What-if Simulator", to: "/what-if", icon: FlaskConical },
  { label: "Backtesting", to: "/backtest", icon: History },
  { label: "Value Chain Inbox", to: "/inbox", icon: Inbox },
];

export function AppShell({ children }: { children: ReactNode }) {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const { asOf, setAsOf } = useDateFilters();

  const navContent = (
    <div className="flex h-full flex-col bg-slate-900 text-slate-200">
      <div className="flex h-14 items-center justify-between border-b border-slate-800 px-4">
        <div className="flex items-center gap-2.5 overflow-hidden">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-md bg-amber-600 text-white">
            <Factory className="h-4 w-4" />
          </div>
          {!collapsed && (
            <div className="truncate">
              <div className="text-sm font-semibold tracking-tight text-white">
                Destila
              </div>
              <div className="text-[11px] text-slate-400">Plan Readiness</div>
            </div>
          )}
        </div>
        <button
          type="button"
          onClick={() => setCollapsed((c) => !c)}
          aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          className="hidden rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:block"
        >
          {collapsed ? <ChevronRight className="h-4 w-4" /> : <ChevronLeft className="h-4 w-4" />}
        </button>
        <button
          type="button"
          onClick={() => setMobileOpen(false)}
          aria-label="Close navigation"
          className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-white lg:hidden"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <nav className="flex-1 space-y-1 overflow-y-auto px-2.5 py-4" aria-label="Main navigation">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              onClick={() => setMobileOpen(false)}
              className={({ isActive }) =>
                `flex items-center justify-between rounded-md px-3 py-2 text-sm font-medium transition-colors ${
                  isActive
                    ? "bg-slate-800 text-white"
                    : item.deferred
                    ? "text-slate-500 hover:bg-slate-800/50 hover:text-slate-300"
                    : "text-slate-300 hover:bg-slate-800/70 hover:text-white"
                }`
              }
            >
              <span className="flex items-center gap-3 truncate">
                <Icon className="h-4 w-4 shrink-0" />
                {!collapsed && <span className="truncate">{item.label}</span>}
              </span>
              {!collapsed && item.deferred && (
                <span className="rounded bg-slate-800 px-1.5 py-0.5 text-[10px] font-medium text-slate-400">
                  Soon
                </span>
              )}
            </NavLink>
          );
        })}
      </nav>

      {!collapsed && (
        <div className="border-t border-slate-800 px-4 py-3 text-[11px] text-slate-400">
          Reference today: <span className="font-mono text-slate-200">{DEFAULT_AS_OF}</span>
        </div>
      )}
    </div>
  );

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Desktop Sidebar */}
      <aside
        className={`hidden shrink-0 transition-all duration-150 lg:block ${
          collapsed ? "w-16" : "w-60"
        }`}
      >
        <div className="sticky top-0 h-screen">{navContent}</div>
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-slate-900/50"
            onClick={() => setMobileOpen(false)}
          />
          <div className="relative z-50 w-64">{navContent}</div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-slate-200 bg-white px-4 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation"
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-sm font-medium text-slate-600">
              Manufacturing Operations &amp; Plan Readiness
            </span>
          </div>

          <div className="flex items-center gap-2">
            <label
              htmlFor="global-as-of"
              className="flex items-center gap-1.5 text-xs font-medium text-slate-600"
            >
              <Calendar className="h-3.5 w-3.5 text-slate-400" />
              <span className="hidden sm:inline">As-of date:</span>
            </label>
            <input
              id="global-as-of"
              type="date"
              value={asOf}
              onChange={(e) => setAsOf(e.target.value || DEFAULT_AS_OF)}
              className="rounded-md border border-slate-300 bg-white px-2.5 py-1 text-xs font-medium text-slate-800 shadow-2xs focus:border-slate-500 focus:outline-none"
            />
            {asOf !== DEFAULT_AS_OF && (
              <button
                type="button"
                onClick={() => setAsOf(DEFAULT_AS_OF)}
                className="rounded-md border border-slate-200 px-2 py-1 text-xs text-slate-600 hover:bg-slate-100"
              >
                Reset
              </button>
            )}
          </div>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          {children}
        </main>
      </div>
    </div>
  );
}
