import { FEATURE_SHORT, fmt2, fmtPct } from "@/lib/api";

export default function Factors({ factors, testId = "factor-list" }) {
  if (!factors?.length) return null;
  const max = Math.max(...factors.map((f) => Math.abs(f.effect_pct)), 1);
  return (
    <div data-testid={testId} className="space-y-1.5">
      <div className="label-caps">Değeri en çok etkileyen etkenler (SHAP)</div>
      {factors.map((f) => (
        <div key={f.feature} className="grid grid-cols-[1fr_auto] items-center gap-x-2 text-xs">
          <span className="truncate text-slate-300">{FEATURE_SHORT[f.feature] || f.feature} <span className="font-mono text-muted-foreground">({fmt2(f.value)})</span></span>
          <span className={`font-mono ${f.effect_pct >= 0 ? "text-emerald-300" : "text-red-300"}`}>{fmtPct(f.effect_pct)}</span>
          <div className="col-span-2 h-1 rounded bg-slate-800">
            <div className={`h-1 rounded ${f.effect_pct >= 0 ? "bg-emerald-400" : "bg-red-400"}`} style={{ width: `${(Math.abs(f.effect_pct) / max) * 100}%` }} />
          </div>
        </div>
      ))}
    </div>
  );
}
