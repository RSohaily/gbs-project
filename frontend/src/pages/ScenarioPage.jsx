import { useState } from "react";
import { CircleMarker, Circle, Tooltip } from "react-leaflet";
import BaseMap, { GridOverlay } from "@/components/BaseMap";
import { DeltaLegend } from "@/components/Legend";
import { Button } from "@/components/ui/button";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { api, errMsg, fmt, fmt2, fmtPct } from "@/lib/api";
import { toast } from "sonner";
import { Loader2, Play, TrainFront, Trees, Building2, Trash2 } from "lucide-react";

const MODES = [["station", "Metro istasyonu ekle", TrainFront], ["park", "Park ekle", Trees], ["zone", "Emsal bölgesi seç", Building2]];

const Kpi = ({ label, value, testId }) => (
  <div className="rounded bg-slate-900/70 p-2"><div className="label-caps">{label}</div><div data-testid={testId} className="font-mono text-lg">{value}</div></div>
);

export default function ScenarioPage() {
  const [mode, setMode] = useState("station");
  const [stations, setStations] = useState([]);
  const [parks, setParks] = useState([]);
  const [zone, setZone] = useState(null);
  const [useZone, setUseZone] = useState(true);
  const [emsal, setEmsal] = useState(0.6);
  const [radius, setRadius] = useState(1.5);
  const [res, setRes] = useState(null);
  const [loading, setLoading] = useState(false);

  const onClick = ({ lat, lng }) => {
    const p = { lat, lon: lng };
    if (mode === "station") setStations([...stations, p]);
    else if (mode === "park") setParks([...parks, p]);
    else setZone(p);
  };
  const run = async () => {
    setLoading(true);
    try {
      const body = { emsal, stations, parks, emsal_zone: useZone ? zone : null, emsal_radius_km: radius };
      setRes((await api.post("/scenario", body)).data);
    } catch (e) { toast.error(errMsg(e)); } finally { setLoading(false); }
  };
  const clear = () => { setStations([]); setParks([]); setZone(null); setRes(null); setEmsal(0.6); };

  return (
    <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
      <aside className="scroll-thin w-full shrink-0 space-y-4 overflow-y-auto border-r border-border p-4 lg:w-[400px]">
        <div><h2 className="font-display text-xl font-bold">Senaryo Analizi</h2><p className="text-sm text-muted-foreground">Haritaya metro istasyonu veya park ekleyin, emsali değiştirin ve tahmini değerlerin nasıl değiştiğini görün.</p></div>
        <section className="panel space-y-3 p-3">
          <div className="label-caps">Haritaya tıklama modu</div>
          <div className="grid gap-1.5">
            {MODES.map(([k, l, Icon]) => (
              <button key={k} data-testid={`scenario-mode-${k}`} onClick={() => setMode(k)}
                className={`flex items-center gap-2 rounded border px-2.5 py-1.5 text-sm transition-colors ${mode === k ? "border-primary bg-primary/15 text-sky-200" : "border-border text-slate-300 hover:bg-secondary"}`}>
                <Icon className="h-4 w-4" />{l}
              </button>
            ))}
          </div>
          <div data-testid="scenario-counts" className="font-mono text-xs text-muted-foreground">{stations.length} istasyon · {parks.length} park · bölge {zone ? "seçili" : "yok"}</div>
        </section>
        <section className="panel space-y-3 p-3">
          <div className="label-caps">Emsal (referans parsel, mevcut 0,60): <span data-testid="scenario-emsal-value" className="font-mono text-sky-300">{fmt2(emsal)}</span></div>
          <Slider data-testid="scenario-emsal-slider" value={[emsal]} min={0.1} max={2} step={0.05} onValueChange={([v]) => setEmsal(v)} />
          <div className="flex items-center justify-between text-xs">
            <span>Yalnızca seçili bölgede uygula</span>
            <Switch data-testid="scenario-zone-switch" checked={useZone} onCheckedChange={setUseZone} />
          </div>
          {useZone && (<>
            <div className="label-caps">Bölge yarıçapı: <span className="font-mono text-sky-300">{fmt2(radius)} km</span></div>
            <Slider data-testid="scenario-radius-slider" value={[radius]} min={0.3} max={5} step={0.1} onValueChange={([v]) => setRadius(v)} />
            {!zone && <p className="text-[11px] text-amber-300">Bölge seçilmedi: "Emsal bölgesi seç" modunda haritaya tıklayın, aksi halde emsal tüm alana uygulanır.</p>}
          </>)}
        </section>
        <div className="flex gap-2">
          <Button data-testid="scenario-calculate-btn" className="flex-1" onClick={run} disabled={loading}>
            {loading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Play className="mr-2 h-4 w-4" />}Senaryoyu hesapla
          </Button>
          <Button data-testid="scenario-clear-btn" variant="secondary" onClick={clear}><Trash2 className="h-4 w-4" /></Button>
        </div>
        {res && (
          <section data-testid="scenario-results" className="panel fade-up space-y-3 p-3">
            <div className="grid grid-cols-2 gap-2">
              <Kpi label="Etkilenen alan (≥%1)" value={`${fmt2(res.stats.affected_km2)} km²`} testId="scenario-affected" />
              <Kpi label="Etkilenen ort. değişim" value={fmtPct(res.stats.affected_mean_pct)} testId="scenario-delta-kpi" />
              <Kpi label="En yüksek artış" value={fmtPct(res.stats.max_change_pct)} testId="scenario-max" />
              <Kpi label="Yeni medyan" value={`${fmt(res.stats.new_median_m2)} TL/m²`} testId="scenario-median" />
            </div>
            <DeltaLegend />
            <div className="label-caps">En çok etkilenen ilanlar</div>
            <table data-testid="scenario-top-table" className="w-full text-xs">
              <tbody className="font-mono">{res.top_listings.map((l) => (
                <tr key={l.id} className="border-t border-border/50"><td className="py-1 font-sans">{l.mahalle} · {l.imar}</td><td className="text-right">{fmt(l.pred_m2)} → {fmt(l.new_pred_m2)}</td><td className={`text-right ${l.change_pct >= 0 ? "text-emerald-300" : "text-red-300"}`}>{fmtPct(l.change_pct)}</td></tr>
              ))}</tbody>
            </table>
          </section>
        )}
      </aside>
      <div className="relative min-h-[420px] flex-1">
        <BaseMap testId="scenario-map" onClick={onClick}>
          <GridOverlay kind={res ? res.image : "value"} opacity={res ? 0.85 : 0.45} />
          {zone && useZone && <Circle center={[zone.lat, zone.lon]} radius={radius * 1000} pathOptions={{ color: "#f97316", dashArray: "4 4", fillOpacity: 0.05 }} />}
          {stations.map((s, i) => <CircleMarker key={`s${i}`} center={[s.lat, s.lon]} radius={8} pathOptions={{ color: "#fff", weight: 2, fillColor: "#a78bfa", fillOpacity: 1 }}><Tooltip permanent direction="top">M{i + 1}</Tooltip></CircleMarker>)}
          {parks.map((s, i) => <CircleMarker key={`p${i}`} center={[s.lat, s.lon]} radius={8} pathOptions={{ color: "#fff", weight: 2, fillColor: "#22c55e", fillOpacity: 1 }}><Tooltip permanent direction="top">P{i + 1}</Tooltip></CircleMarker>)}
        </BaseMap>
      </div>
    </div>
  );
}
