import { Clock } from "lucide-react";
import { Card } from "../components/ui/Card";

export function DeferredPage({
  title,
  phaseLabel,
  description,
}: {
  title: string;
  phaseLabel: string;
  description: string;
}) {
  return (
    <div className="space-y-4">
      <h1 className="text-xl font-semibold text-slate-900">{title}</h1>
      <Card>
        <div className="flex items-start gap-3">
          <div className="rounded-md bg-slate-100 p-2 text-slate-600">
            <Clock className="h-5 w-5" />
          </div>
          <div>
            <div className="text-sm font-semibold text-slate-900">
              Scheduled for {phaseLabel}
            </div>
            <p className="mt-1 text-xs text-slate-600">{description}</p>
          </div>
        </div>
      </Card>
    </div>
  );
}
