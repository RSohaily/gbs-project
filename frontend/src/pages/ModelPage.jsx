import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { CircleMarker, Tooltip as LTooltip } from "react-leaflet";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis, Cell } from "recharts";
import BaseMap from "@/components/BaseMap";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { api, fmt, fmt2, FEATURE_SHORT } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { Trophy } from "lucide-react";

const LISA = { HH: ["#ef4444", "Yüksek-Yüksek (sıcak nokta)"], LL: ["#3b82f6", "Düşük-Düşük (soğuk nokta)"], HL: ["#f97316", "Yüksek-Düşük (aykırı)"], LH: ["#06b6d4", "Düşük-Yüksek (aykırı)"], NS: ["#64748b", "Anlamsız (p ≥ 0,05)"] };
const MODEL_COLORS = { "Random Forest": "#10b981", XGBoost: "#f59e0b", LightGBM: "#38bdf8" };
const TT = { contentStyle: { background: "#0f172a", border: "1px solid #334155", fontSize: 12 }, labelStyle: { color: "#e2e8f0" } };

const Section = ({ title, sub, children, testId }) => (
  <section data-testid={testId} className="panel p-4">
    <h3 className="font-display text-base font-semibold">{title}</h3>
    {sub && <p className="mb-3 text-xs text-muted-foreground">{sub}</p>}
    {children}
  </section>
);

const MetricsTable = ({ r }) => (
  <table data-testid="model-metrics-table" className="w-full text-sm">
    <thead className="text-left text-xs text-muted-foreground"><tr><th className="py-1">Model</th><th className="text-right">R²</th><th className="text-right">RMSE (TL/m²)</th><th className="text-right">MAE (TL/m²)</th><th className="pl-4">En iyi parametreler</th></tr></thead>
    <tbody>{Object.entries(r.results).map(([name, m]) => (
      <tr key={name} data-testid={`metrics-row-${name.replace(" ", "-")}`} className={`border-t border-border/60 ${name === r.best_model ? "bg-sky-500/10" : ""}`}>
        <td className="py-2 font-medium">{name === r.best_model && <Trophy className="mr-1 inline h-3.5 w-3.5 text-amber-300" />}{name}</td>
        <td className="text-right font-mono">{fmt2(m.r2)}</td><td className="text-right font-mono">{fmt(m.rmse)}</td><td className="text-right font-mono">{fmt(m.mae)}</td>
        <td className="pl-4 font-mono text-[10px] text-muted-foreground">{Object.entries(m.best_params).map(([k, v]) => `${k}=${v}`).join(", ")}</td>
      </tr>
    ))}</tbody>
  </table>
);

const MetricCharts = ({ r }) => {
  const rows = Object.entries(r.results).map(([name, m]) => ({ name, r2: +m.r2.toFixed(3), rmse: Math.round(m.rmse) }));
  return (
    <div className="mt-4 grid gap-4 md:grid-cols-2">
      {[["r2", "R² (yüksek daha iyi)"], ["rmse", "RMSE TL/m² (düşük daha iyi)"]].map(([k, t]) => (
        <div key={k} data-testid={`chart-${k}`}>
          <div className="label-caps mb-1">{t}</div>
          <ResponsiveContainer width="100%" height={180}>
            <BarChart data={rows}><CartesianGrid stroke="#1e293b" vertical={false} /><XAxis dataKey="name" tick={{ fill: "#94a3b8", fontSize: 11 }} /><YAxis tick={{ fill: "#94a3b8", fontSize: 11 }} /><Tooltip {...TT} />
              <Bar dataKey={k} radius={[3, 3, 0, 0]}>{rows.map((x) => <Cell key={x.name} fill={MODEL_COLORS[x.name]} />)}</Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      ))}
    </div>
  );
};

const Shap = ({ r }) => {
  const data = r.shap_importance.map((s) => ({ name: FEATURE_SHORT[s.feature] || s.feature, v: +s.mean_abs_shap.toFixed(4) }));
  const deps = Object.keys(r.shap_dependence);
  return (
    <div className="grid gap-4 xl:grid-cols-[1.2fr_1fr]">
      <div data-testid="shap-bar-chart">
        <ResponsiveContainer width="100%" height={460}>
          <BarChart data={data} layout="vertical" margin={{ left: 40 }}><CartesianGrid stroke="#1e293b" horizontal={false} />
            <XAxis type="number" tick={{ fill: "#94a3b8", fontSize: 11 }} /><YAxis type="category" dataKey="name" width={150} tick={{ fill: "#cbd5e1", fontSize: 11 }} /><Tooltip {...TT} />
            <Bar dataKey="v" name="ort. |SHAP|" fill="#38bdf8" radius={[0, 3, 3, 0]} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <Tabs defaultValue={deps[0]}>
        <div className="label-caps mb-1">SHAP bağımlılık grafikleri (en önemli 4 öznitelik)</div>
        <TabsList className="flex-wrap">{deps.map((d) => <TabsTrigger key={d} value={d} data-testid={`shap-dep-tab-${d}`} className="text-xs">{FEATURE_SHORT[d]}</TabsTrigger>)}</TabsList>
        {deps.map((d) => (
          <TabsContent key={d} value={d}>
            <ResponsiveContainer width="100%" height={340}>
              <ScatterChart><CartesianGrid stroke="#1e293b" /><XAxis dataKey="x" type="number" name={FEATURE_SHORT[d]} tick={{ fill: "#94a3b8", fontSize: 11 }} /><YAxis dataKey="shap" type="number" name="SHAP" tick={{ fill: "#94a3b8", fontSize: 11 }} /><Tooltip {...TT} />
                <Scatter data={r.shap_dependence[d]} fill="#f59e0b" fillOpacity={0.7} />
              </ScatterChart>
            </ResponsiveContainer>
          </TabsContent>
        ))}
      </Tabs>
    </div>
  );
};

const dec = (v, n) => v.toLocaleString("tr-TR", { minimumFractionDigits: n, maximumFractionDigits: n });

const MoranCard = ({ title, m, testId }) => (
  <div data-testid={testId} className="rounded border border-border bg-slate-900/60 p-3">
    <div className="label-caps">{title}</div>
    <div className="font-mono text-2xl font-bold">I = {dec(m.I, 3)}</div>
    <div className="font-mono text-xs text-muted-foreground">z = {dec(m.z_score, 2)} · p = {dec(m.p_value, 3)} · E[I] = {dec(m.expected_I, 4)}</div>
    <div className="mt-1 text-xs text-slate-300">{m.p_value < 0.05 ? (m.I > 0 ? "Anlamlı pozitif mekânsal kümelenme." : "Anlamlı dağılım (negatif otokorelasyon).") : "Anlamlı mekânsal otokorelasyon yok."}</div>
  </div>
);

const Lisa = ({ r }) => (
  <div className="grid gap-4 lg:grid-cols-[320px_1fr]">
    <div className="space-y-3">
      <MoranCard title="Global Moran's I – log(TL/m²)" m={r.moran_price} testId="moran-price" />
      <MoranCard title="Global Moran's I – model artıkları" m={r.moran_residual} testId="moran-residual" />
      <div className="space-y-1">{Object.entries(LISA).map(([k, [c, l]]) => (
        <div key={k} className="flex items-center justify-between text-xs"><span className="flex items-center gap-2"><span className="h-2.5 w-2.5 rounded-full" style={{ background: c }} />{l}</span><span className="font-mono">{r.lisa_counts[k]}</span></div>
      ))}</div>
      <p className="text-[11px] text-muted-foreground">Komşuluk: 8 en yakın komşu (satır standardize). Global için 999, yerel için 499 permütasyon.</p>
    </div>
    <div className="h-[420px] overflow-hidden rounded border border-border">
      <BaseMap testId="lisa-map" showPois={false} zoom={10}>
        {r.lisa.map((p, i) => (
          <CircleMarker key={i} center={[p.lat, p.lon]} radius={5} pathOptions={{ color: "#0b1220", weight: 1, fillColor: LISA[p.cluster][0], fillOpacity: 0.95 }}>
            <LTooltip>{LISA[p.cluster][1]} · {fmt(p.fiyat_m2)} TL/m² · p={dec(p.p, 3)}</LTooltip>
          </CircleMarker>
        ))}
      </BaseMap>
    </div>
  </div>
);

export default function ModelPage() {
  const { data: meta } = useMeta();
  const { data: r } = useQuery({ queryKey: ["report", meta.model.version], queryFn: () => api.get("/model/report").then((x) => x.data) });
  const [showTuning, setShowTuning] = useState(false);
  if (!r) return <div className="p-6 text-muted-foreground">Rapor yükleniyor…</div>;
  return (
    <div className="scroll-thin flex-1 space-y-4 overflow-y-auto p-4 lg:p-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h2 className="font-display text-2xl font-bold">Model Karşılaştırma</h2>
          <p data-testid="model-summary" className="text-sm text-muted-foreground">Sürüm v{r.version} · {new Date(r.trained_at).toLocaleString("tr-TR")} · {r.n_samples} ilan · {r.n_features} öznitelik · En iyi model: <b className="text-sky-300">{r.best_model}</b></p>
          {r.cleaning && <p data-testid="cleaning-summary" className="text-xs text-muted-foreground">Veri temizleme: {r.cleaning.ham_ilan} ilan → arsa olmayan ve 50 m² altı {r.cleaning.arsa_olmayan_cikarilan} ve aykırı değer (log TL/m², 3×IQR) {r.cleaning.aykiri_deger_cikarilan} ilan çıkarıldı → {r.cleaning.egitimde_kullanilan} ilan.</p>}
          <p className="text-xs text-muted-foreground">{r.cv.method} · {r.cv.folds} katman · {r.cv.n_blocks} blok · {r.cv.target}</p>
        </div>
      </div>
      <Section title="Doğruluk metrikleri (mekânsal blok CV)" sub="Her model için 3 hiperparametre kombinasyonu denendi; en düşük RMSE veren seçildi." testId="model-metrics-section">
        <MetricsTable r={r} />
        <MetricCharts r={r} />
        <button data-testid="toggle-tuning" onClick={() => setShowTuning(!showTuning)} className="mt-3 text-xs text-sky-300 hover:underline">{showTuning ? "Ayar sonuçlarını gizle" : "Tüm hiperparametre ayar sonuçlarını göster"}</button>
        {showTuning && (
          <table data-testid="tuning-table" className="mt-2 w-full text-xs">
            <thead className="text-left text-muted-foreground"><tr><th>Model</th><th>Parametreler</th><th className="text-right">R²</th><th className="text-right">RMSE</th></tr></thead>
            <tbody>{r.tuning.map((t, i) => <tr key={i} className="border-t border-border/50"><td className="py-1">{t.model}</td><td className="font-mono text-[10px] text-muted-foreground">{Object.entries(t.params).map(([k, v]) => `${k}=${v}`).join(", ")}</td><td className="text-right font-mono">{fmt2(t.r2)}</td><td className="text-right font-mono">{fmt(t.rmse)}</td></tr>)}</tbody>
          </table>
        )}
      </Section>
      <Section title={`SHAP açıklaması – ${r.best_model}`} sub="Ortalama mutlak SHAP değeri (log TL/m² ölçeğinde): her özniteliğin tahmine ortalama katkısı." testId="shap-section"><Shap r={r} /></Section>
      <Section title="Mekânsal otokorelasyon – Global Moran's I ve LISA" testId="lisa-moran-container"><Lisa r={r} /></Section>
    </div>
  );
}
