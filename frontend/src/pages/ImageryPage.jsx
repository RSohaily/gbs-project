import { useQuery } from "@tanstack/react-query";
import { ImageOverlay } from "react-leaflet";
import { useState } from "react";
import BaseMap from "@/components/BaseMap";
import { Slider } from "@/components/ui/slider";
import { api, BACKEND, fmt2 } from "@/lib/api";
import { Satellite } from "lucide-react";

export default function ImageryPage() {
  const { data: m } = useQuery({ queryKey: ["imagery"], queryFn: () => api.get("/imagery/meta").then((r) => r.data) });
  const [opacity, setOpacity] = useState(1);
  if (!m) return <div className="p-6 text-muted-foreground">Yükleniyor…</div>;
  const b = m.bounds;
  return (
    <div className="flex min-h-0 flex-1 flex-col lg:flex-row">
      <div className="relative min-h-[420px] flex-1">
        <BaseMap testId="imagery-map" showPois={false}>
          <ImageOverlay url={`${BACKEND}/api/imagery/rgb.jpg`} bounds={[[b.south, b.west], [b.north, b.east]]} opacity={opacity} />
        </BaseMap>
      </div>
      <aside className="w-full shrink-0 space-y-4 border-l border-border p-4 lg:w-[360px]">
        <div className="flex items-center gap-2"><Satellite className="h-5 w-5 text-primary" /><h2 className="font-display text-xl font-bold">Uydu Görüntüsü</h2></div>
        <section data-testid="imagery-info" className="panel space-y-2 p-3 text-sm">
          <div><div className="label-caps">Görüntü tarihi</div><div data-testid="imagery-date" className="font-mono text-2xl font-bold">{new Date(m.date).toLocaleDateString("tr-TR")}</div></div>
          <div><div className="label-caps">Ürün</div>{m.product}</div>
          <div><div className="label-caps">Bantlar</div>{m.bands}</div>
          <div><div className="label-caps">Çözünürlük (gösterim)</div>{m.resolution_m} m</div>
          <div><div className="label-caps">Sahneler (bulut %)</div>
            <ul className="font-mono text-[11px] text-muted-foreground">{m.scenes.map((s, i) => <li key={s}>{s} ({fmt2(m.cloud_cover[i])})</li>)}</ul>
          </div>
        </section>
        <div className="space-y-2">
          <div className="label-caps">Saydamlık</div>
          <Slider data-testid="imagery-opacity" value={[opacity]} min={0.2} max={1} step={0.05} onValueChange={([v]) => setOpacity(v)} />
        </div>
        <p className="text-xs text-muted-foreground">NDVI, NDBI ve MNDWI öznitelikleri aynı tarihli sahnelerden hesaplanmıştır. Aynı görüntü GEE'de scripts/gee/sentinel2_rgb.js ile üretilebilir.</p>
      </aside>
    </div>
  );
}
