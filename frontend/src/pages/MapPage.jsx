import { useState } from "react";
import L from "leaflet";
import { CircleMarker, Tooltip } from "react-leaflet";
import BaseMap, { GridOverlay, PoiLegend } from "@/components/BaseMap";
import { ValueLegend, IndexLegend } from "@/components/Legend";
import EstimateCard from "@/components/EstimateCard";
import { Slider } from "@/components/ui/slider";
import { Switch } from "@/components/ui/switch";
import { useMeta, useListings } from "@/lib/meta";
import { api, errMsg, LABEL_COLOR } from "@/lib/api";
import { toast } from "sonner";

const LAYERS = [["value", "Değer ısı haritası"], ["index", "Fiyat endeksi"], ["", "Kapalı"]];

const Chip = ({ active, onClick, children, testId, color }) => (
  <button data-testid={testId} onClick={onClick}
    className={`flex items-center gap-1.5 rounded border px-2 py-1 text-xs transition-colors duration-150 ${active ? "border-primary bg-primary/15 text-sky-200" : "border-border text-slate-400 hover:bg-secondary"}`}>
    {color && <span className="h-2 w-2 rounded-full" style={{ background: color }} />}{children}
  </button>
);

export default function MapPage() {
  const { data: meta } = useMeta();
  const { data: listings = [] } = useListings(meta?.model?.version);
  const [layer, setLayer] = useState("value");
  const [opacity, setOpacity] = useState(0.75);
  const [showPts, setShowPts] = useState(true);
  const [imars, setImars] = useState([]);
  const [classes, setClasses] = useState([]);
  const [sel, setSel] = useState(null);
  const toggle = (arr, set, v) => set(arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v]);

  const shown = listings.filter((l) => (!imars.length || imars.includes(l.imar)) && (!classes.length || classes.includes(l.value_class)));

  const estimate = async (payload, listing = null) => {
    setSel({ loading: true, lat: payload.lat, lon: payload.lon, listing });
    try {
      const { data } = await api.post("/predict", payload);
      setSel({ ...data, lat: payload.lat, lon: payload.lon, listing });
    } catch (e) { setSel(null); toast.error(errMsg(e)); }
  };

  const clickListing = (l) => estimate({ lat: l.lat, lon: l.lon, alan_m2: l.alan_m2, imar: l.imar, emsal: l.emsal, gabari: l.gabari, tapu: l.tapu }, l);

  return (
    <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
      <div className="relative min-h-[420px] flex-1">
        <BaseMap onClick={(ll) => estimate({ lat: ll.lat, lon: ll.lng })}>
          <GridOverlay kind={layer} opacity={opacity} />
          {showPts && shown.map((l) => (
            <CircleMarker key={l.id} center={[l.lat, l.lon]} radius={4.5}
              pathOptions={{ color: "#0b1220", weight: 1, fillColor: meta.value_classes[l.value_class].color, fillOpacity: 0.95 }}
              eventHandlers={{ click: (e) => { L.DomEvent.stopPropagation(e); clickListing(l); } }}>
              <Tooltip>{l.mahalle} · {l.imar} · {Math.round(l.fiyat_m2).toLocaleString("tr-TR")} TL/m²</Tooltip>
            </CircleMarker>
          ))}
          {sel && <CircleMarker center={[sel.lat, sel.lon]} radius={9} pathOptions={{ color: "#fff", weight: 2, fill: false }} />}
        </BaseMap>
      </div>
      <aside data-testid="map-side-panel" className="scroll-thin w-full shrink-0 space-y-4 overflow-y-auto border-l border-border bg-slate-950/60 p-4 lg:w-[400px]">
        <EstimateCard sel={sel} />
        <section className="panel space-y-3 p-3">
          <div className="label-caps">Izgara katmanı (100 m)</div>
          <div className="flex flex-wrap gap-1.5">
            {LAYERS.map(([k, l]) => <Chip key={k} testId={`layer-${k || "off"}`} active={layer === k} onClick={() => setLayer(k)}>{l}</Chip>)}
          </div>
          <div className="flex items-center gap-3">
            <span className="text-xs text-muted-foreground">Saydamlık</span>
            <Slider data-testid="layer-opacity-slider" value={[opacity]} min={0.2} max={1} step={0.05} onValueChange={([v]) => setOpacity(v)} />
          </div>
          {layer === "value" && <ValueLegend />}
          {layer === "index" && <IndexLegend />}
        </section>
        <section className="panel space-y-3 p-3">
          <div className="flex items-center justify-between">
            <div className="label-caps">İlan noktaları ({shown.length}/{listings.length})</div>
            <Switch data-testid="toggle-listings" checked={showPts} onCheckedChange={setShowPts} />
          </div>
          <div className="label-caps">İmar</div>
          <div className="flex flex-wrap gap-1.5">
            {meta.imar.map((i) => <Chip key={i} testId={`filter-imar-${i}`} active={imars.includes(i)} onClick={() => toggle(imars, setImars, i)}>{i}</Chip>)}
          </div>
          <div className="label-caps">Değer sınıfı (TL/m²)</div>
          <div className="flex flex-wrap gap-1.5">
            {meta.value_classes.map((c, i) => <Chip key={i} testId={`filter-class-${i}`} color={c.color} active={classes.includes(i)} onClick={() => toggle(classes, setClasses, i)}>{c.label}</Chip>)}
          </div>
          <PoiLegend />
          <div className="flex gap-3 text-[11px] text-muted-foreground">
            {Object.entries(LABEL_COLOR).map(([k, c]) => <span key={k} className="flex items-center gap-1"><span className="h-2 w-2 rounded-full" style={{ background: c }} />{k}: ilan / tahmin {k === "Ucuz" ? "< 0,85" : k === "Makul" ? "0,85–1,15" : "> 1,15"}</span>)}
          </div>
        </section>
      </aside>
    </div>
  );
}
