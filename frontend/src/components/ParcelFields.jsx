import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useMeta } from "@/lib/meta";

const Field = ({ label, children }) => (
  <div className="space-y-1"><Label className="label-caps">{label}</Label>{children}</div>
);

const Num = ({ id, value, onChange, step = "any" }) => (
  <Input data-testid={id} type="number" step={step} value={value} onChange={(e) => onChange(e.target.value)} className="font-mono" />
);

export default function ParcelFields({ value, onChange, prefix = "parcel", withPrice = false, withLocation = true }) {
  const { data } = useMeta();
  const set = (k) => (v) => onChange({ ...value, [k]: v });
  return (
    <div className="grid grid-cols-2 gap-3">
      {withLocation && (<>
        <Field label="Enlem (lat)"><Num id={`${prefix}-lat`} value={value.lat} onChange={set("lat")} /></Field>
        <Field label="Boylam (lon)"><Num id={`${prefix}-lon`} value={value.lon} onChange={set("lon")} /></Field>
      </>)}
      <Field label="Alan (m²)"><Num id={`${prefix}-area`} value={value.alan_m2} onChange={set("alan_m2")} /></Field>
      <Field label="İmar durumu">
        <Select value={value.imar} onValueChange={set("imar")}>
          <SelectTrigger data-testid={`${prefix}-imar-select`}><SelectValue /></SelectTrigger>
          <SelectContent>{data?.imar.map((i) => <SelectItem key={i} value={i}>{i}</SelectItem>)}</SelectContent>
        </Select>
      </Field>
      <Field label="Emsal (KAKS)"><Num id={`${prefix}-emsal`} value={value.emsal} onChange={set("emsal")} step="0.05" /></Field>
      <Field label="Gabari (m)"><Num id={`${prefix}-gabari`} value={value.gabari} onChange={set("gabari")} step="0.5" /></Field>
      <Field label="Tapu durumu">
        <Select value={value.tapu} onValueChange={set("tapu")}>
          <SelectTrigger data-testid={`${prefix}-tapu-select`}><SelectValue /></SelectTrigger>
          <SelectContent>{data?.tapu.map((i) => <SelectItem key={i} value={i}>{i}</SelectItem>)}</SelectContent>
        </Select>
      </Field>
      {withPrice && <Field label="İstenen fiyat (TL)"><Num id={`${prefix}-price`} value={value.fiyat_tl} onChange={set("fiyat_tl")} step="1000" /></Field>}
    </div>
  );
}

export const toPayload = (v) => ({
  lat: +v.lat, lon: +v.lon, alan_m2: +v.alan_m2, imar: v.imar, emsal: +v.emsal, gabari: +v.gabari, tapu: v.tapu,
  ...(v.fiyat_tl !== undefined ? { fiyat_tl: +v.fiyat_tl } : {}),
});
