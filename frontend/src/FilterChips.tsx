import { TouchButton } from "./TouchButton";

export function FilterChips({
  label,
  values,
  active,
  select,
  display,
}: {
  label: string;
  values: string[];
  active: string[];
  select: (value: string) => void;
  display?: (value: string) => string;
}) {
  return (
    <div className="library-chips" role="group" aria-label={label}>
      {values.map((v) => (
        <TouchButton
          key={v}
          aria-pressed={active.includes(v)}
          className={active.includes(v) ? "primary" : "secondary"}
          onClick={() => select(v)}
        >
          {display?.(v) ?? v}
        </TouchButton>
      ))}
    </div>
  );
}
