import { useEffect, useRef, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { api, download, errMsg, fmt, fmt2 } from "@/lib/api";
import { useMeta } from "@/lib/meta";
import { toast } from "sonner";
import { Download, FileUp, Loader2, RefreshCw, RotateCcw, CheckCircle2, XCircle } from "lucide-react";

const DOWNLOADS = [
  ["valuation_results.csv", "Değerleme sonuçları (CSV)"], ["regression_dataset.csv", "regression_dataset.csv"],
  ["value_points.csv", "value_points.csv"], ["value_points.geojson", "value_points (GeoJSON)"], ["value_points.gpkg", "value_points (GeoPackage)"],
  ["data_dictionary.md", "data_dictionary.md"], ["model_report.json", "Model raporu (JSON)"], ["template.csv", "Boş ilan şablonu (CSV)"],
];

const Panel = ({ title, children, testId }) => (
  <section data-testid={testId} className="panel space-y-3 p-4"><h3 className="font-display text-base font-semibold">{title}</h3>{children}</section>
);

const UploadPanel = () => {
  const qc = useQueryClient();
  const ref = useRef();
  const [mode, setMode] = useState("replace");
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState(null);
  const send = async () => {
    const f = ref.current?.files?.[0];
    if (!f) return toast.error("Lütfen bir CSV veya GeoJSON dosyası seçin.");
    const fd = new FormData(); fd.append("file", f); fd.append("mode", mode);
    setBusy(true);
    try { const { data } = await api.post("/upload", fd); setRes(data); if (data.ok) { toast.success(`${data.inserted} ilan yüklendi. Modeli yeniden eğitin.`); qc.invalidateQueries({ queryKey: ["dataset"] }); qc.invalidateQueries({ queryKey: ["meta"] }); } }
    catch (e) { toast.error(errMsg(e)); } finally { setBusy(false); }
  };
  return (
    <Panel title="1 · Yeni veri yükle" testId="upload-panel">
      <p className="text-xs text-muted-foreground">CSV (virgül/noktalı virgül) veya GeoJSON (Point). Zorunlu sütunlar: lat, lon, fiyat_tl, alan_m2, imar, emsal, gabari, tapu, ilan_tarihi (imar, emsal, gabari ve tapu ilanda yazmıyorsa boş bırakılabilir). İsteğe bağlı: ilan_no, url, mahalle, kimden. Satıcı adı/telefon sütunları otomatik silinir.</p>
      <Button data-testid="download-template-btn" variant="secondary" size="sm" onClick={() => download("template.csv")}><Download className="mr-2 h-4 w-4" />Şablonu indir</Button>
      <input data-testid="dataset-upload-input" ref={ref} type="file" accept=".csv,.geojson,.json" className="block w-full text-xs file:mr-3 file:rounded file:border-0 file:bg-secondary file:px-3 file:py-1.5 file:text-slate-200" />
      <Select value={mode} onValueChange={setMode}>
        <SelectTrigger data-testid="upload-mode-select"><SelectValue /></SelectTrigger>
        <SelectContent>
          <SelectItem value="replace">Tüm veriyi değiştir (önerilen)</SelectItem>
          <SelectItem value="append_uploaded">Orijinal saha verisini kaldır, yüklenenlere ekle</SelectItem>
          <SelectItem value="append">Mevcut veriye ekle</SelectItem>
        </SelectContent>
      </Select>
      <Button data-testid="upload-submit-btn" onClick={send} disabled={busy} className="w-full">{busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <FileUp className="mr-2 h-4 w-4" />}Yükle ve doğrula</Button>
      {res && (
        <div data-testid="upload-result" className={`rounded border p-3 text-xs ${res.ok ? "border-emerald-500/40 bg-emerald-500/10" : "border-red-500/40 bg-red-500/10"}`}>
          <div className="mb-1 flex items-center gap-1.5 font-semibold">{res.ok ? <CheckCircle2 className="h-4 w-4 text-emerald-300" /> : <XCircle className="h-4 w-4 text-red-300" />}
            {res.ok ? `${res.inserted} ilan eklendi · toplam ${res.total}` : `Yükleme reddedildi${res.n_errors ? ` (${res.n_errors} hata)` : ""}`}</div>
          <ul data-testid="upload-errors" className="list-disc space-y-0.5 pl-4 text-red-200">{res.errors.map((e, i) => <li key={i}>{e}</li>)}</ul>
          <ul data-testid="upload-warnings" className="list-disc space-y-0.5 pl-4 text-amber-200">{res.warnings.map((e, i) => <li key={i}>{e}</li>)}</ul>
        </div>
      )}
    </Panel>
  );
};

const Compare = ({ versions }) => {
  if (versions.length < 2) return <p className="text-xs text-muted-foreground">Karşılaştırma için en az iki sürüm gerekir. Yeniden eğitimden sonra önce/sonra doğruluğu burada görünür.</p>;
  const [after, before] = versions;
  const a = after.results[after.best_model], b = before.results[before.best_model];
  const row = (k, l, d) => (
    <tr className="border-t border-border/50"><td className="py-1">{l}</td><td className="text-right font-mono">{d(b[k])}</td><td className="text-right font-mono">{d(a[k])}</td>
      <td className={`text-right font-mono ${(k === "r2" ? a[k] >= b[k] : a[k] <= b[k]) ? "text-emerald-300" : "text-red-300"}`}>{k === "r2" ? fmt2(a[k] - b[k]) : fmt(a[k] - b[k])}</td></tr>
  );
  return (
    <table data-testid="before-after-table" className="w-full text-xs">
      <thead className="text-left text-muted-foreground"><tr><th></th><th className="text-right">Önce v{before.version} ({before.best_model})</th><th className="text-right">Sonra v{after.version} ({after.best_model})</th><th className="text-right">Fark</th></tr></thead>
      <tbody>{row("r2", "R²", fmt2)}{row("rmse", "RMSE (TL/m²)", fmt)}{row("mae", "MAE (TL/m²)", fmt)}
        <tr className="border-t border-border/50"><td className="py-1">İlan sayısı</td><td className="text-right font-mono">{before.n_samples}</td><td className="text-right font-mono">{after.n_samples}</td><td /></tr></tbody>
    </table>
  );
};

const RetrainPanel = ({ versions }) => {
  const qc = useQueryClient();
  const { data: st } = useQuery({ queryKey: ["retrain-status"], queryFn: () => api.get("/retrain/status").then((r) => r.data), refetchInterval: (q) => (q.state.data?.running ? 1500 : false) });
  const [wasRunning, setWasRunning] = useState(false);
  useEffect(() => {
    if (!st) return;
    if (st.running) { setWasRunning(true); return; }
    if (wasRunning) {
      setWasRunning(false);
      if (st.error) toast.error(`Eğitim hatası: ${st.error}`); else toast.success("Model yeniden eğitildi; haritalar ve endeks güncellendi.");
      qc.invalidateQueries();
    }
  }, [st, wasRunning, qc]);
  const start = async () => {
    try { const { data } = await api.post("/retrain"); qc.setQueryData(["retrain-status"], { ...data.status, running: true }); } catch (e) { toast.error(errMsg(e)); }
  };
  return (
    <Panel title="2 · Modeli yeniden eğit" testId="retrain-panel">
      <p className="text-xs text-muted-foreground">Üç model (RF, XGBoost, LightGBM) mekânsal blok CV ile yeniden ayarlanır; en iyisi seçilir, 100 m ızgara değerleri ve fiyat endeksi yeniden üretilir.</p>
      <Button data-testid="retrain-model-btn" onClick={start} disabled={st?.running} className="w-full">{st?.running ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : <RefreshCw className="mr-2 h-4 w-4" />}{st?.running ? "Eğitiliyor…" : "Yeniden eğit"}</Button>
      <div data-testid="retrain-status" className="font-mono text-xs text-muted-foreground">Durum: {st?.stage}{st?.error ? ` – ${st.error}` : ""}</div>
      <div className="label-caps">Önce / sonra doğruluk</div>
      <Compare versions={versions} />
    </Panel>
  );
};

export default function DataPage() {
  const qc = useQueryClient();
  const { data: meta } = useMeta();
  const { data: ds } = useQuery({ queryKey: ["dataset", meta.dataset.total], queryFn: () => api.get("/dataset").then((r) => r.data) });
  const { data: versions = [] } = useQuery({ queryKey: ["versions", meta.model.version], queryFn: () => api.get("/versions").then((r) => r.data) });
  const reset = async () => {
    if (!window.confirm("Tüm mevcut ilanlar silinip orijinal Çankaya saha verisi (350 ilan) geri yüklenecek. Emin misiniz?")) return;
    await api.post("/dataset/reset-original"); toast.success("Orijinal veri geri yüklendi. Modeli yeniden eğitin."); qc.invalidateQueries();
  };
  const s = ds?.summary;
  return (
    <div className="scroll-thin flex-1 space-y-4 overflow-y-auto p-4 lg:p-6">
      <div><h2 className="font-display text-2xl font-bold">Veri ve Model</h2><p className="text-sm text-muted-foreground">Elle toplanan ilanları yükleyin, modeli yeniden eğitin ve sonuçları indirin.</p></div>
      <div data-testid="dataset-summary" className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {[["Toplam ilan", s?.total], ["Saha verisi (Çankaya)", s?.field], ["Yüklenen ilan", s ? s.total - s.field : null], ["Medyan TL/m²", s?.median_m2], ["Modelde kullanılan", s?.cleaning?.egitimde_kullanilan]].map(([l, v]) => (
          <div key={l} className="panel p-3"><div className="label-caps">{l}</div><div className="font-mono text-2xl font-bold">{fmt(v)}</div></div>
        ))}
      </div>
      {s?.missing && <p data-testid="missing-summary" className="text-xs text-muted-foreground">İlanda belirtilmeyen alanlar: {Object.entries(s.missing).map(([k, v]) => `${k} ${v}`).join(" · ")}. Bu değerler boş bırakılmıştır; ağaç tabanlı modeller eksik değerlerle doğrudan çalışır.</p>}
      {s && s.total !== s.trained_rows && <div data-testid="retrain-needed" className="rounded border border-sky-500/40 bg-sky-500/10 px-3 py-2 text-xs text-sky-200">Veri seti değişti; güncel sonuçlar için modeli yeniden eğitin.</div>}
      <div className="grid gap-4 lg:grid-cols-2"><UploadPanel /><RetrainPanel versions={versions} /></div>
      <Panel title="3 · İndirmeler" testId="downloads-panel">
        <p className="text-xs text-muted-foreground">Kamuya açık dosyalarda ilan_no ve URL yer almaz.</p>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
          {DOWNLOADS.map(([f, l]) => (
            <Button key={f} data-testid={`download-${f.replace(".", "-")}`} variant="secondary" className="justify-start" onClick={() => download(f)}><Download className="mr-2 h-4 w-4" />{l}</Button>
          ))}
        </div>
      </Panel>
      <Panel title="Model sürümleri" testId="versions-panel">
        <table data-testid="versions-table" className="w-full text-xs">
          <thead className="text-left text-muted-foreground"><tr><th>Sürüm</th><th>Tarih</th><th>En iyi model</th><th className="text-right">R²</th><th className="text-right">RMSE</th><th className="text-right">İlan</th><th className="pl-4">Veri</th></tr></thead>
          <tbody>{versions.map((v) => (
            <tr key={v.version} className="border-t border-border/50"><td className="py-1 font-mono">v{v.version}</td><td>{new Date(v.trained_at).toLocaleString("tr-TR")}</td><td>{v.best_model}</td><td className="text-right font-mono">{fmt2(v.results[v.best_model].r2)}</td><td className="text-right font-mono">{fmt(v.results[v.best_model].rmse)}</td><td className="text-right font-mono">{v.n_samples}</td><td className="pl-4">{v.data_source === "saha" ? "Saha (Çankaya)" : "Yüklenen"}</td></tr>
          ))}</tbody>
        </table>
      </Panel>
      <Panel title="Veri önizleme (ilk 25 satır)" testId="dataset-preview">
        <div className="scroll-thin overflow-x-auto">
          <table className="w-full whitespace-nowrap text-xs">
            <thead className="text-left text-muted-foreground"><tr>{["mahalle", "semt", "lat", "lon", "fiyat_tl", "alan_m2", "imar", "emsal", "gabari", "tapu", "kimden", "ilan_tarihi", "kaynak"].map((c) => <th key={c} className="pr-3">{c}</th>)}</tr></thead>
            <tbody className="font-mono">{ds?.preview.map((r) => (
              <tr key={r.id} className="border-t border-border/50">{["mahalle", "semt", "lat", "lon", "fiyat_tl", "alan_m2", "imar", "emsal", "gabari", "tapu", "kimden", "ilan_tarihi", "kaynak"].map((c) => <td key={c} className="py-1 pr-3">{typeof r[c] === "number" && c !== "lat" && c !== "lon" ? fmt2(r[c]) : r[c]}</td>)}</tr>
            ))}</tbody>
          </table>
        </div>
        <Button data-testid="reset-original-btn" variant="ghost" size="sm" onClick={reset}><RotateCcw className="mr-2 h-4 w-4" />Orijinal veriye dön</Button>
      </Panel>
    </div>
  );
}
