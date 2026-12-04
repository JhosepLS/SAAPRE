import type { Patch } from "../services/apiClient";

interface Props {
  patches: Patch[];
  fromPatch: number;
  toPatch: number;
  onChange: (from: number, to: number) => void;
}

// RF-13: selector de rango de parches para la evolución de métricas.
export default function PatchSelector({ patches, fromPatch, toPatch, onChange }: Props) {
  if (patches.length === 0) return null;
  return (
    <div className="form-row" aria-label="Rango de parches">
      <label>
        Desde el parche
        <select value={fromPatch} onChange={(e) => onChange(Number(e.target.value), toPatch)}>
          {patches.map((p) => (
            <option key={p.patch_id} value={p.patch_id}>
              {p.version_tag}
            </option>
          ))}
        </select>
      </label>
      <label>
        Hasta el parche
        <select value={toPatch} onChange={(e) => onChange(fromPatch, Number(e.target.value))}>
          {patches.map((p) => (
            <option key={p.patch_id} value={p.patch_id}>
              {p.version_tag}
            </option>
          ))}
        </select>
      </label>
    </div>
  );
}
