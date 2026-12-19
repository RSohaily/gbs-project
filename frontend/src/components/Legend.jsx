import { useMeta } from "@/lib/meta";
import { fmt } from "@/lib/api";

export const ValueLegend = () => {
  const { data } = useMeta();
  if (!data) return null;
  const stops = data.value_stops;
  const grad = `linear-gradient(to right, ${stops.map((s) => s.color).join(",")})`;
  return (
    <div data-testid="value-legend">
      <div className="label-caps mb-1.5">Tahmini birim değer (TL/m²) · 1.000 m² konut referans parseli (emsal 0,60)</div>
      <div className="h-2.5 rounded-sm" style={{ background: grad }} />
      <div className="mt-1 flex justify-between font-mono text-[10px] text-muted-foreground">
        {stops.map((s) => <span key={s.value}>{fmt(s.value)}</span>)}
      </div>
    </div>
  );
};

export const IndexLegend = () => {
  const { data } = useMeta();
  if (!data) return null;
  return (
    <div data-testid="index-legend">
      <div className="label-caps mb-1.5">Fiyat endeksi (çalışma alanı medyanı = 100 · {fmt(data.model?.median_m2)} TL/m²)</div>
      <div className="grid grid-cols-6 gap-0.5">
        {data.index_classes.map((c) => (
          <div key={c.label} className="text-center">
            <div className="h-2.5 rounded-sm" style={{ background: c.color }} />
            <div className="mt-1 font-mono text-[10px] text-muted-foreground">{c.label}</div>
          </div>
        ))}
      </div>
    </div>
  );
};

export const ClassLegend = () => {
  const { data } = useMeta();
  if (!data) return null;
  return (
    <div className="space-y-1">
      {data.value_classes.map((c) => (
        <div key={c.label} className="flex items-center gap-2 text-xs">
          <span className="h-2.5 w-2.5 rounded-full" style={{ background: c.color }} />
          <span className="font-mono text-slate-300">{c.label} TL/m²</span>
        </div>
      ))}
    </div>
  );
};

export const DeltaLegend = () => (
  <div data-testid="delta-legend">
    <div className="label-caps mb-1.5">Değer değişimi (%)</div>
    <div className="h-2.5 rounded-sm" style={{ background: "linear-gradient(to right,#3c82f6,#1e293b 45%,#1e293b 55%,#fafa3c,#fa643c)" }} />
    <div className="mt-1 flex justify-between font-mono text-[10px] text-muted-foreground"><span>−25</span><span>0</span><span>+12</span><span>+25</span></div>
  </div>
);
