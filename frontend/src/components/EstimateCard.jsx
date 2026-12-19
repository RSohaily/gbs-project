import { Loader2, MousePointerClick } from "lucide-react";
import Factors from "@/components/Factors";
import { fmt, fmt2, fmtTL, LABEL_STYLE } from "@/lib/api";
import { useMeta } from "@/lib/meta";

const Row = ({ k, v }) => (
  <div className="flex justify-between gap-2 border-b border-border/50 py-1 text-xs last:border-0">
    <span className="text-muted-foreground">{k}</span><span className="text-right font-mono text-slate-200">{v}</span>
  </div>
);

const ListingDetails = ({ l }) => (
  <div data-testid="listing-details" className="rounded border border-border bg-slate-900/60 p-2">
    <div className="mb-1 flex items-center justify-between">
      <span className="label-caps">İlan bilgileri</span>
      <span data-testid="listing-label" className={`rounded border px-2 py-0.5 text-[11px] font-semibold ${LABEL_STYLE[l.label]}`}>{l.label}</span>
    </div>
    {l.baslik && <div className="mb-1 text-xs text-slate-200">{l.baslik}</div>}
    <Row k="Mahalle" v={l.mahalle || "—"} />
    <Row k="İmar" v={l.imar} />
    <Row k="Alan" v={`${fmt(l.alan_m2)} m²`} />
    <Row k="Fiyat" v={fmtTL(l.fiyat_tl)} />
    <Row k="Birim fiyat" v={`${fmt(l.fiyat_m2)} TL/m²`} />
    <Row k="Emsal / Gabari" v={`${l.emsal == null ? "—" : fmt2(l.emsal)} / ${l.gabari == null ? "—" : `${fmt2(l.gabari)} m`}`} />
    <Row k="Tapu" v={l.tapu || "—"} />
    <Row k="Kimden" v={l.kimden || "—"} />
    <Row k="İlan tarihi" v={l.ilan_tarihi} />
    <Row k="İlan / tahmin oranı" v={fmt2(l.ratio)} />
  </div>
);

export default function EstimateCard({ sel }) {
  const { data: meta } = useMeta();
  if (!sel) {
    return (
      <div data-testid="map-click-hint" className="panel flex items-center gap-3 p-4 text-sm text-muted-foreground">
        <MousePointerClick className="h-5 w-5 text-primary" /> Tahmini değer için haritada herhangi bir noktaya ya da bir ilana tıklayın.
      </div>
    );
  }
  if (sel.loading) return <div className="panel flex items-center gap-2 p-4 text-sm"><Loader2 className="h-4 w-4 animate-spin" /> Hesaplanıyor…</div>;
  const cls = meta.value_classes[sel.value_class];
  return (
    <section data-testid="map-click-estimate-card" className="panel fade-up space-y-3 p-3">
      <div className="flex items-start justify-between">
        <div>
          <div className="label-caps">Tahmini birim değer {sel.listing ? "(ilan özellikleriyle)" : `(${fmt(meta.default_parcel.alan_m2)} m² konut, emsal ${fmt2(meta.default_parcel.emsal)})`}</div>
          <div data-testid="estimate-value" className="font-mono text-3xl font-bold tracking-tight">{fmt(sel.pred_m2)} <span className="text-base text-muted-foreground">TL/m²</span></div>
        </div>
        <span className="mt-1 h-3 w-3 rounded-full" style={{ background: cls.color }} />
      </div>
      <div className="grid grid-cols-2 gap-2 text-xs">
        <div className="rounded bg-slate-900/70 p-2"><div className="label-caps">Endeks</div><div data-testid="estimate-index" className="font-mono text-lg">{fmt(sel.index)}</div></div>
        <div className="rounded bg-slate-900/70 p-2"><div className="label-caps">Toplam (parsel)</div><div className="font-mono text-lg">{fmt(sel.pred_total / 1e6)} M TL</div></div>
      </div>
      <div className="font-mono text-[11px] text-muted-foreground">{fmt2(sel.lat)}°K, {fmt2(sel.lon)}°D · {sel.model_name} v{sel.model_version}</div>
      {sel.listing && <ListingDetails l={sel.listing} />}
      <Factors factors={sel.factors} />
    </section>
  );
}
