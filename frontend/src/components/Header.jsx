import { NavLink } from "react-router-dom";
import { Map, Scale, Search, FlaskConical, BarChart3, Database, GraduationCap, Satellite } from "lucide-react";
import { useMeta } from "@/lib/meta";

const NAV = [
  { to: "/", label: "Değer Haritası", icon: Map, id: "nav-deger-haritasi" },
  { to: "/fiyat-kontrolu", label: "Fiyat Kontrolü", icon: Scale, id: "nav-fiyat-kontrolu" },
  { to: "/arama", label: "Arama", icon: Search, id: "nav-arama" },
  { to: "/senaryo", label: "Senaryo", icon: FlaskConical, id: "nav-senaryo" },
  { to: "/model", label: "Model Karşılaştırma", icon: BarChart3, id: "nav-model-karsilastirma" },
  { to: "/veri", label: "Veri ve Model", icon: Database, id: "nav-veri-ve-model" },
  { to: "/uydu", label: "Uydu Görüntüsü", icon: Satellite, id: "nav-uydu" },
];

const ModelPill = () => {
  const { data } = useMeta();
  if (!data?.model) return null;
  return (
    <span data-testid="header-model-version" className="hidden rounded border border-border px-2 py-0.5 font-mono text-[11px] text-muted-foreground xl:inline">
      Model v{data.model.version} · {data.model.best_model} · {new Date(data.model.trained_at).toLocaleDateString("tr-TR")}
    </span>
  );
};

export default function Header() {
  return (
    <header data-testid="app-header" className="z-50 shrink-0 border-b border-border bg-slate-950/90 backdrop-blur-md">
      <div className="flex flex-wrap items-center gap-x-6 gap-y-2 px-4 py-2.5">
        <div className="min-w-0">
          <h1 data-testid="app-title" className="font-display text-base font-bold leading-tight tracking-tight sm:text-lg">
            Karar Destek için CBS ve Makine Öğrenmesi Tabanlı Arsa Değerleme Sistemi
          </h1>
          <p className="font-mono text-[11px] text-sky-300/80">Çalışma alanı: Çankaya, Ankara · BSM419 Coğrafi Bilgi Sistemleri · Karabük Üniversitesi</p>
        </div>
        <nav className="flex flex-wrap gap-1 lg:ml-auto">
          {NAV.map(({ to, label, icon: Icon, id }) => (
            <NavLink key={to} to={to} end data-testid={id}
              className={({ isActive }) => `flex items-center gap-1.5 rounded px-2.5 py-1.5 text-xs font-medium transition-colors duration-150 ${isActive ? "bg-primary text-primary-foreground" : "text-slate-300 hover:bg-secondary"}`}>
              <Icon className="h-3.5 w-3.5" />{label}
            </NavLink>
          ))}
        </nav>
      </div>
      <div className="flex flex-wrap items-center gap-x-5 gap-y-1 border-t border-border/60 bg-slate-900/60 px-4 py-1.5 text-[11px]">
        <span data-testid="academic-info-badge" className="flex flex-wrap items-center gap-x-3 text-slate-300">
          <GraduationCap className="h-3.5 w-3.5 text-sky-400" />
          <span>Hazırlayan: Rukhsar Sohaily – <span className="font-mono">2310205503</span></span>
          <span className="text-muted-foreground">Danışman: Dr. Öğr. Üyesi Sohaib K. M. Abujayyab</span>
        </span>
        <span className="lg:ml-auto"><ModelPill /></span>
      </div>
    </header>
  );
}
