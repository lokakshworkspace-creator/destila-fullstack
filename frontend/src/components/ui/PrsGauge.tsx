import { formatNumber, formatPercent } from "../../utils/format";

export function PrsGauge({
  prs,
  totalBuildable,
  totalCompleted,
  totalRemaining,
  totalPlanned,
}: {
  prs: number;
  totalBuildable: number;
  totalCompleted: number;
  totalRemaining: number;
  totalPlanned: number;
}) {
  const clamped = Math.min(100, Math.max(0, prs));
  const strokeColor =
    clamped >= 80 ? "#059669" : clamped >= 50 ? "#d97706" : "#e11d48";
  const radius = 54;
  const circumference = 2 * Math.PI * radius;
  const dashOffset = circumference - (clamped / 100) * circumference;
  const additionalBuildable = Math.max(0, totalBuildable - totalCompleted);

  return (
    <div className="flex flex-col items-center gap-5 sm:flex-row sm:items-center">
      <div className="relative flex h-36 w-36 shrink-0 items-center justify-center">
        <svg className="h-36 w-36 -rotate-90" viewBox="0 0 128 128" aria-label={`PRS ${clamped}%`}>
          <circle
            cx="64"
            cy="64"
            r={radius}
            fill="none"
            stroke="#e2e8f0"
            strokeWidth="12"
          />
          <circle
            cx="64"
            cy="64"
            r={radius}
            fill="none"
            stroke={strokeColor}
            strokeWidth="12"
            strokeLinecap="round"
            strokeDasharray={circumference}
            strokeDashoffset={dashOffset}
          />
        </svg>
        <div className="absolute text-center">
          <div className="text-2xl font-bold tabular-nums text-slate-900">
            {formatPercent(clamped)}
          </div>
          <div className="text-[11px] font-medium uppercase tracking-wider text-slate-500">
            PRS
          </div>
        </div>
      </div>

      <div className="flex-1 space-y-2 text-sm">
        <p className="text-slate-700">
          <span className="font-semibold text-slate-900">
            {formatNumber(totalBuildable)}
          </span>{" "}
          of{" "}
          <span className="font-semibold text-slate-900">
            {formatNumber(totalPlanned)}
          </span>{" "}
          planned finished-good units are buildable or already completed as of the
          selected date.
        </p>
        <div className="grid grid-cols-1 gap-2 pt-1 text-xs text-slate-600 sm:grid-cols-3">
          <div className="rounded-md bg-slate-50 px-3 py-2 border border-slate-200">
            <div className="text-slate-500">Already Completed</div>
            <div className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {formatNumber(totalCompleted)} units
            </div>
          </div>
          <div className="rounded-md bg-slate-50 px-3 py-2 border border-slate-200">
            <div className="text-slate-500">Additional Buildable</div>
            <div className="mt-0.5 font-semibold tabular-nums text-emerald-700">
              {formatNumber(additionalBuildable)} units
            </div>
          </div>
          <div className="rounded-md bg-slate-50 px-3 py-2 border border-slate-200">
            <div className="text-slate-500">Remaining Unbuilt</div>
            <div className="mt-0.5 font-semibold tabular-nums text-slate-900">
              {formatNumber(totalRemaining)} units
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
