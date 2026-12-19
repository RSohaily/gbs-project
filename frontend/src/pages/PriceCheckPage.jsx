import { useState } from "react";
import { CircleMarker, Tooltip } from "react-leaflet";
import BaseMap from "@/components/BaseMap";
import ParcelFields, { toPayload } from "@/components/ParcelFields";
import Factors from "@/components/Factors";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api, errMsg, fmt, fmt2, fmtPct, fmtTL, LABEL_STYLE, LABEL_COLOR } from "@/lib/api";
import { useMeta, useListings } from "@/lib/meta";
import { toast } from "sonner";
import { Loader2, Scale } from "lucide-react";

const INIT = { lat: "39.8629", lon: "32.6503", alan_m2: "620", imar: "Konut", emsal: "0.60", gabari: "9.5", tapu: "Müstakil", fiyat_tl: "18500000" };

const Gauge = ({ r }) => {
  const lo = r.band.low_m2, hi = r.band.high_m2;
  const min = Math.min(lo * 0.6, r.asking_m2 * 0.9), max = Math.max(hi * 1.4, r.asking_m2 * 1.1);
  const pos = (v) => `${((v - min) / (max - min)) * 100}%`;
  return (
    <div className="px-6"><div data-testid="price-gauge" className="relative mt-6 h-3 rounded bg-slate-800">
      <div className="absolute h-3 rounded-l bg-emerald-500/50" style={{ left: 0, width: pos(lo) }} />
      <div className="absolute h-3 bg-sky-500/50" style={{ left: pos(lo), width: `calc(${pos(hi)} - ${pos(lo)})` }} />
      <div className="absolute h-3 rounded-r bg-red-500/50" style={{ left: pos(hi), right: 0 }} />
      <div className="absolute -top-5 -translate-x-1/2 font-mono text-[10px] text-white" style={{ left: pos(r.asking_m2) }}>İstenen</div>
      <div className="absolute -top-1 h-5 w-0.5 -translate-x-1/2 bg-white" style={{ left: pos(r.asking_m2) }} />
      <div className="absolute top-4 -translate-x-1/2 font-mono text-[10px] text-muted-foreground" style={{ left: pos(lo) }}>{fmt(lo)}</div>
      <div className="absolute top-4 -translate-x-1/2 font-mono text-[10px] text-muted-foreground" style={{ left: pos(hi) }}>{fmt(hi)}</div>
    </div></div>
  );
};

const Result = ({ r }) => (
  <section data-testid="price-check-result" className="panel fade-up space-y-4 p-4">
    <div className="flex flex-wrap items-center justify-between gap-3">
      <span data-testid="price-check-result-badge" className={`rounded border px-4 py-1.5 font-display text-2xl font-bold ${LABEL_STYLE[r.label]}`}>{r.label}</span>
      <span data-testid="price-check-diff" className="font-mono text-lg">{fmtPct(r.diff_pct)} <span className="text-xs text-muted-foreground">tahmine göre</span></span>
    </div>
    <div className="grid grid-cols-2 gap-3 text-sm">
      <div><div className="label-caps">İstenen</div><div className="font-mono text-lg">{fmt(r.asking_m2)} TL/m²</div><div className="font-mono text-xs text-muted-foreground">{fmtTL(r.asking_total)}</div></div>
      <div><div className="label-caps">Model tahmini (adil değer)</div><div data-testid="price-check-pred" className="font-mono text-lg">{fmt(r.pred_m2)} TL/m²</div><div className="font-mono text-xs text-muted-foreground">{fmtTL(r.pred_total)}</div></div>
    </div>
    <Gauge r={r} />
    <p className="pt-3 text-xs text-muted-foreground">Makul aralık: tahminin ±%15'i ({fmt(r.band.low_m2)} – {fmt(r.band.high_m2)} TL/m²). Endeks: {fmt(r.index)}.</p>
    <Factors factors={r.factors} />
    <div>
      <div className="label-caps mb-1">En yakın emsal ilanlar</div>
      <table data-testid="comparables-table" className="w-full text-xs">
        <thead className="text-muted-foreground"><tr className="text-left"><th>Mahalle</th><th>İmar</th><th className="text-right">m²</th><th className="text-right">TL/m²</th><th className="text-right">Uzaklık</th></tr></thead>
        <tbody className="font-mono">{r.comparables.map((c, i) => (
          <tr key={i} className="border-t border-border/50"><td className="font-sans">{c.mahalle}</td><td className="font-sans">{c.imar}</td><td className="text-right">{fmt(c.alan_m2)}</td><td className="text-right">{fmt(c.fiyat_m2)}</td><td className="text-right">{fmt2(c.dist_km)} km</td></tr>
        ))}</tbody>
      </table>
    </div>
  </section>
);

export default function PriceCheckPage() {
  const { data: meta } = useMeta();
  const { data: listings = [] } = useListings(meta?.model?.version);
  const [form, setForm] = useState(INIT);
  const [res, setRes] = useState(null);
  const [loading, setLoading] = useState(false);

  const pick = (id) => {
    const l = listings.find((x) => x.id === id);
    if (l) setForm({ lat: String(l.lat), lon: String(l.lon), alan_m2: String(l.alan_m2), imar: l.imar, emsal: String(l.emsal ?? meta.default_parcel.emsal), gabari: String(l.gabari ?? meta.default_parcel.gabari), tapu: l.tapu, fiyat_tl: String(l.fiyat_tl) });
  };
  const submit = async () => {
    setLoading(true);
    try { setRes((await api.post("/price-check", toPayload(form))).data); } catch (e) { toast.error(errMsg(e)); } finally { setLoading(false); }
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
      <aside className="scroll-thin w-full shrink-0 space-y-4 overflow-y-auto border-r border-border p-4 lg:w-[440px]">
        <div><h2 className="font-display text-xl font-bold">Fiyat Kontrolü</h2><p className="text-sm text-muted-foreground">Parseli girin veya bir ilan seçin; istenen fiyat model tahminiyle ±%15 bant içinde karşılaştırılır.</p></div>
        <div data-testid="price-check-form" className="panel space-y-3 p-3">
          <Select onValueChange={pick}>
            <SelectTrigger data-testid="price-check-listing-select"><SelectValue placeholder="Listeden ilan seç (isteğe bağlı)" /></SelectTrigger>
            <SelectContent className="max-h-72">{listings.map((l) => <SelectItem key={l.id} value={l.id}>{l.mahalle} · {l.imar} · {fmt(l.alan_m2)} m² · {fmtTL(l.fiyat_tl)}</SelectItem>)}</SelectContent>
          </Select>
          <p className="text-[11px] text-muted-foreground">Konumu seçmek için sağdaki haritaya tıklayabilirsiniz.</p>
          <ParcelFields value={form} onChange={setForm} prefix="pc" withPrice />
          <Button data-testid="price-check-submit-btn" className="w-full" onClick={submit} disabled={loading}>
            {loading ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <Scale className="mr-2 h-4 w-4" />}Fiyatı kontrol et
          </Button>
        </div>
        {res && <Result r={res} />}
      </aside>
      <div className="relative min-h-[400px] flex-1">
        <BaseMap testId="price-check-map" onClick={(ll) => setForm({ ...form, lat: ll.lat.toFixed(6), lon: ll.lng.toFixed(6) })}>
          {res?.comparables.map((c, i) => <CircleMarker key={i} center={[c.lat, c.lon]} radius={5} pathOptions={{ color: "#fbbf24", fillColor: "#fbbf24", fillOpacity: 0.7 }}><Tooltip>Emsal: {fmt(c.fiyat_m2)} TL/m²</Tooltip></CircleMarker>)}
          {form.lat && form.lon && !Number.isNaN(+form.lat) && <CircleMarker center={[+form.lat, +form.lon]} radius={8} pathOptions={{ color: "#fff", weight: 2, fillColor: res ? LABEL_COLOR[res.label] : "#38bdf8", fillOpacity: 0.9 }} />}
        </BaseMap>
      </div>
    </div>
  );
}
