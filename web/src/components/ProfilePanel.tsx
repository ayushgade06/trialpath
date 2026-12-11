// The profile: who the search is for. Everything here stays in this browser.
import { useMemo, useState, useId } from "react";
import { X, Save, Trash2 } from "lucide-react";
import type { Profile, City } from "../lib/engine";
import { BIOMARKERS, PERSONAS, RADII } from "../lib/vocab";

export interface Meta {
  snapshot_date: string; conditions: { cid: string; name: string; trials: number }[];
  drugs: { name: string; synonyms?: string[]; class?: string }[]; cities: City[]; store: Record<string, number>;
}

function Seg<T extends string | number | null>({ value, options, onChange, label }: { value: T; options: [T, string][]; onChange: (v: T) => void; label: string }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([v, l]) => (
        <button key={String(v)} type="button" aria-pressed={value === v} onClick={() => onChange(value === v && v !== null ? (null as T) : v)}>{l}</button>
      ))}
    </div>
  );
}

function DrugPicker({ meta, value, onChange }: { meta: Meta; value: string[]; onChange: (v: string[]) => void }) {
  const [q, setQ] = useState("");
  const [active, setActive] = useState(0);
  const id = useId();
  const options = useMemo(() => {
    const s = q.trim().toLowerCase();
    if (!s) return [];
    return meta.drugs
      .filter((d) => !value.includes(d.name) && (d.name.includes(s) || d.synonyms?.some((x) => x.toLowerCase().includes(s))))
      .slice(0, 8);
  }, [q, meta.drugs, value]);
  const add = (name: string) => { onChange([...value, name]); setQ(""); setActive(0); };
  return (
    <div className="field">
      <label htmlFor={id}>Treatments received so far</label>
      {value.length > 0 && (
        <div className="chips">
          {value.map((d) => <span className="chip" key={d}>{d}<button type="button" aria-label={`Remove ${d}`} onClick={() => onChange(value.filter((x) => x !== d))}><X size={14} /></button></span>)}
        </div>
      )}
      <div className="combo">
        <input id={id} className="input" placeholder="Type a drug or brand, e.g. Kadcyla" value={q} autoComplete="off"
          role="combobox" aria-expanded={options.length > 0} aria-controls={`${id}-list`} aria-activedescendant={options.length ? `${id}-${active}` : undefined}
          onChange={(e) => { setQ(e.target.value); setActive(0); }}
          onKeyDown={(e) => {
            if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => Math.min(a + 1, options.length - 1)); }
            if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => Math.max(a - 1, 0)); }
            if (e.key === "Enter" && options[active]) { e.preventDefault(); add(options[active].name); }
            if (e.key === "Escape") setQ("");
          }} />
        {options.length > 0 && (
          <ul id={`${id}-list`} role="listbox">
            {options.map((d, i) => (
              <li key={d.name} id={`${id}-${i}`} role="option" aria-selected={i === active} onMouseDown={(e) => { e.preventDefault(); add(d.name); }}>
                {d.name}<small>{d.class}</small>
              </li>
            ))}
          </ul>
        )}
      </div>
      <p className="hint">Brand names work too. Drug classes come from the graph: T-DM1 counts as an anti-HER2 ADC.</p>
    </div>
  );
}

export function ProfilePanel({ meta, profile, personaId, onChange, onPersona, saved, onSave, onLoadSaved, onDeleteSaved }: {
  meta: Meta; profile: Profile; personaId: string | null;
  onChange: (p: Profile) => void; onPersona: (id: string) => void;
  saved: { id: string; name: string; json: string }[]; onSave: () => void; onLoadSaved: (p: Profile, id: string) => void; onDeleteSaved: (id: string) => void;
}) {
  const set = <K extends keyof Profile>(k: K, v: Profile[K]) => onChange({ ...profile, [k]: v });
  const diagnoses = useMemo(() => meta.conditions.filter((c) => /neoplasm|carcinoma|cancer|tumou?r/i.test(c.name)).slice(0, 60), [meta]);
  const bios = profile.biomarkers ?? {};
  const bioStatus = (n: string) => { const v = bios[n]; return typeof v === "string" ? v : v?.status ?? null; };
  const setBio = (n: string, v: string | null) => {
    const next = { ...bios };
    if (v == null) delete next[n]; else next[n] = v;
    set("biomarkers", next);
  };
  const isLung = profile.conditions.some((c) => /lung|bronch/i.test(meta.conditions.find((x) => x.cid === c)?.name ?? ""));
  const shownBios = BIOMARKERS.filter((b) => isLung ? !["HER2", "Hormone receptor (ER/PR)", "ESR1 mutation", "PIK3CA mutation"].includes(b.name) : !["EGFR mutation", "ALK rearrangement", "ROS1 rearrangement", "KRAS G12C"].includes(b.name));

  return (
    <div className="profile-inner">
      <section>
        <h2 className="section-title">Start from an example</h2>
        <div className="personas">
          {PERSONAS.map((p) => (
            <button key={p.id} className="persona" aria-pressed={personaId === p.id} onClick={() => onPersona(p.id)}>
              <strong>{p.profile.name}</strong><span>{p.blurb}</span>
            </button>
          ))}
        </div>
        <p className="hint" style={{ marginTop: "0.4rem" }}>Fictional people. Edit anything below; results update as you go.</p>
      </section>

      {saved.length > 0 && (
        <section>
          <h2 className="section-title">Saved in this browser</h2>
          <div className="saved">
            {saved.map((s) => (
              <div className="saved-item" key={s.id}>
                <button className="btn btn-quiet" onClick={() => onLoadSaved(JSON.parse(s.json), s.id)}>{s.name}</button>
                <button className="btn btn-danger" aria-label={`Delete saved profile ${s.name}`} onClick={() => onDeleteSaved(s.id)}><Trash2 size={16} /></button>
              </div>
            ))}
          </div>
        </section>
      )}

      <h2 className="group">Patient and diagnosis</h2>
      <section className="field">
        <label htmlFor="dx">Diagnosis</label>
        <select id="dx" className="input" value={profile.conditions[0] ?? ""} onChange={(e) => set("conditions", [e.target.value])}>
          {diagnoses.map((c) => <option key={c.cid} value={c.cid}>{c.name} ({c.trials})</option>)}
        </select>
      </section>

      <div className="row2">
        <div className="field">
          <label htmlFor="age">Age</label>
          <input id="age" className="input" type="number" min={1} max={110} value={profile.age}
            onChange={(e) => e.target.value && set("age", Math.max(1, Math.min(110, Number(e.target.value))))} />
        </div>
        <div className="field">
          <span className="label" id="sex-l">Sex</span>
          <Seg label="Sex" value={profile.sex} options={[["FEMALE", "Female"], ["MALE", "Male"]]} onChange={(v) => v && set("sex", v)} />
        </div>
      </div>

      <section className="field">
        <span className="label">Stage</span>
        <Seg label="Disease setting" value={profile.setting ?? null} options={[["early", "Early-stage"], ["metastatic", "Advanced"], [null, "Not sure"]]} onChange={(v) => set("setting", v)} />
      </section>

      <section className="field">
        <span className="label">Test results</span>
        <div className="bio">
          {shownBios.map((b) => (
            <FragmentRow key={b.name} label={b.label}>
              <Seg label={b.label} value={bioStatus(b.name)} options={[...b.options, [null, "?"]] as [string | null, string][]} onChange={(v) => setBio(b.name, v)} />
            </FragmentRow>
          ))}
        </div>
        <p className="hint">"?" means not tested or not known. Unknowns become questions, never guesses.</p>
      </section>

      <h2 className="group">Treatment and health</h2>
      <DrugPicker meta={meta} value={profile.drugs ?? []} onChange={(v) => set("drugs", v)} />

      <div className="row2">
        <div className="field">
          <label htmlFor="lines">Lines for advanced disease</label>
          <select id="lines" className="input" value={profile.prior_lines ?? ""} onChange={(e) => set("prior_lines", e.target.value === "" ? null : Number(e.target.value))}>
            <option value="">Not sure</option>
            {[0, 1, 2, 3, 4, 5].map((n) => <option key={n} value={n}>{n === 5 ? "5 or more" : n}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="ecog">Daily activity (ECOG)</label>
          <select id="ecog" className="input" value={profile.ecog ?? ""} onChange={(e) => set("ecog", e.target.value === "" ? null : Number(e.target.value))}>
            <option value="">Not sure</option>
            <option value="0">0 · fully active</option><option value="1">1 · light work</option>
            <option value="2">2 · up most of the day</option><option value="3">3 · mostly resting</option><option value="4">4 · bedbound</option>
          </select>
        </div>
      </div>

      <section className="field">
        <span className="label">Brain metastases</span>
        <Seg label="Brain metastases" value={profile.brain_mets ?? null} options={[["none", "None"], ["treated_stable", "Treated"], ["active", "Active"], [null, "?"]]} onChange={(v) => set("brain_mets", v)} />
      </section>
      <section className="field">
        <span className="label">Measurable on a scan (RECIST)</span>
        <Seg label="Measurable disease" value={profile.measurable ?? null} options={[["yes", "Yes"], ["no", "No"], [null, "?"]]} onChange={(v) => set("measurable", v)} />
      </section>

      <h2 className="group">Where to look</h2>
      <div className="row2">
        <div className="field">
          <label htmlFor="city">Nearest city</label>
          <select id="city" className="input" value={profile.city ?? ""} onChange={(e) => onChange({ ...profile, city: e.target.value, lat: null, lon: null })}>
            {meta.cities.map((c) => <option key={c.name} value={c.name}>{c.name}</option>)}
          </select>
        </div>
        <div className="field">
          <label htmlFor="radius">Travel up to</label>
          <select id="radius" className="input" value={profile.max_km ?? ""} onChange={(e) => set("max_km", e.target.value === "" ? null : Number(e.target.value))}>
            {RADII.map(([v, l]) => <option key={l} value={v ?? ""}>{l}</option>)}
          </select>
        </div>
      </div>

      <button className="btn btn-quiet" onClick={onSave}><Save size={16} /> Save profile in this browser</button>
    </div>
  );
}

const FragmentRow = ({ label, children }: { label: string; children: React.ReactNode }) => (<><span className="name">{label}</span>{children}</>);
