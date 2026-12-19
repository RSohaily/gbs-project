import { MapContainer, TileLayer, GeoJSON, ImageOverlay, CircleMarker, Tooltip, useMapEvents } from "react-leaflet";
import { useMeta, useContextLayers } from "@/lib/meta";
import { BACKEND } from "@/lib/api";
import { useState } from "react";
import { Globe } from "lucide-react";

const POI_COLOR = { metro: "#a78bfa", school: "#fbbf24", hospital: "#f472b6", park: "#4ade80", university: "#38bdf8" };
const POI_NAME = { metro: "Metro/Ankaray", school: "Okul", hospital: "Hastane", park: "Park", university: "Üniversite" };

const ClickHandler = ({ onClick }) => {
  useMapEvents({ click: (e) => onClick?.(e.latlng) });
  return null;
};

const ctxStyle = (f) => {
  const k = f.properties.kind;
  if (k === "boundary") return { color: "#38bdf8", weight: 1.5, dashArray: "6 4", fill: false };
  return { color: "#94a3b8", weight: 0.8, opacity: 0.6, fill: false };
};

export const ContextLayers = ({ showPois = true }) => {
  const { data } = useContextLayers();
  if (!data) return null;
  const shapes = { ...data, features: data.features.filter((f) => f.geometry.type !== "Point") };
  const pois = data.features.filter((f) => f.geometry.type === "Point");
  return (
    <>
      <GeoJSON data={shapes} style={ctxStyle} interactive={false} />
      {showPois && pois.map((p, i) => (
        <CircleMarker key={i} center={[p.geometry.coordinates[1], p.geometry.coordinates[0]]} radius={p.properties.kind === "metro" ? 4.5 : 2.5}
          pathOptions={{ color: "#0b1220", weight: 1, fillColor: POI_COLOR[p.properties.kind], fillOpacity: 1 }}>
          <Tooltip>{POI_NAME[p.properties.kind]}: {p.properties.name}</Tooltip>
        </CircleMarker>
      ))}
    </>
  );
};

export const GridOverlay = ({ kind, opacity = 0.75 }) => {
  const { data } = useMeta();
  if (!data?.model || !kind) return null;
  const b = data.bbox;
  const url = kind.startsWith("/api") ? `${BACKEND}${kind}` : `${BACKEND}/api/layers/${kind}.png?v=${data.model.version}`;
  return <ImageOverlay key={url} url={url} bounds={[[b.south, b.west], [b.north, b.east]]} opacity={opacity} className="pixelated" />;
};

export const PoiLegend = () => (
  <div className="flex flex-wrap gap-3 text-[11px] text-slate-300">
    {Object.entries(POI_NAME).map(([k, v]) => (
      <span key={k} className="flex items-center gap-1"><span className="h-2 w-2 rounded-full" style={{ background: POI_COLOR[k] }} />{v}</span>
    ))}
  </div>
);

export default function BaseMap({ children, onClick, testId = "map-container", zoom = 11, showPois = true }) {
  const { data } = useMeta();
  const [tiles, setTiles] = useState(true);
  const c = data?.center || { lat: 39.79, lng: 32.8 };
  return (
    <div className="relative h-full w-full" data-testid={testId}>
      <MapContainer center={[c.lat, c.lng]} zoom={zoom} minZoom={10} className="h-full w-full" preferCanvas>
        {tiles && (
          <TileLayer url="https://tile.openstreetmap.org/{z}/{x}/{y}.png" className="osm-dark"
            attribution='&copy; OpenStreetMap katkıcıları' />
        )}
        <ContextLayers showPois={showPois} />
        {children}
        <ClickHandler onClick={onClick} />
      </MapContainer>
      <button data-testid="basemap-toggle" onClick={() => setTiles(!tiles)}
        className="absolute bottom-6 left-3 z-[500] flex items-center gap-1.5 rounded border border-border bg-slate-900/90 px-2 py-1 text-[11px] text-slate-200 transition-colors hover:bg-slate-800">
        <Globe className="h-3.5 w-3.5" /> Çevrimiçi altlık: {tiles ? "Açık" : "Kapalı"}
      </button>
    </div>
  );
}
