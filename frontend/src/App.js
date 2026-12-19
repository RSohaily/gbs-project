import { BrowserRouter, Routes, Route } from "react-router-dom";
import { Toaster } from "sonner";
import Header from "@/components/Header";
import MapPage from "@/pages/MapPage";
import PriceCheckPage from "@/pages/PriceCheckPage";
import SearchPage from "@/pages/SearchPage";
import ScenarioPage from "@/pages/ScenarioPage";
import ModelPage from "@/pages/ModelPage";
import DataPage from "@/pages/DataPage";
import ImageryPage from "@/pages/ImageryPage";
import { useMeta } from "@/lib/meta";
import { Loader2 } from "lucide-react";

const Gate = ({ children }) => {
  const { data } = useMeta();
  if (data?.ready) return children;
  return (
    <div data-testid="model-loading" className="flex flex-1 items-center justify-center gap-3 text-muted-foreground">
      <Loader2 className="h-5 w-5 animate-spin text-primary" />
      <span>Model hazırlanıyor… {data?.status?.stage || ""}</span>
    </div>
  );
};

export default function App() {
  return (
    <BrowserRouter>
      <div className="flex h-screen flex-col overflow-hidden">
        <Header />
        <main className="flex min-h-0 flex-1 flex-col">
          <Gate>
            <Routes>
              <Route path="/" element={<MapPage />} />
              <Route path="/fiyat-kontrolu" element={<PriceCheckPage />} />
              <Route path="/arama" element={<SearchPage />} />
              <Route path="/senaryo" element={<ScenarioPage />} />
              <Route path="/model" element={<ModelPage />} />
              <Route path="/veri" element={<DataPage />} />
              <Route path="/uydu" element={<ImageryPage />} />
            </Routes>
          </Gate>
        </main>
        <footer data-testid="disclaimer-banner" className="shrink-0 border-t border-border bg-slate-950 px-4 py-1 text-center text-[10px] text-muted-foreground">
          Sonuçlar yalnızca yol göstericidir; resmi bir uzman değerlemesi yerine geçmez.
        </footer>
      </div>
      <Toaster theme="dark" position="bottom-right" richColors />
    </BrowserRouter>
  );
}
