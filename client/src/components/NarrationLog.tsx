import { useEffect, useRef } from "react";
import type { Turn } from "@rpg/shared";

export function NarrationLog({ turns, pending }: { turns: Turn[]; pending: boolean }) {
  const endRef = useRef<HTMLLIElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [turns.length, pending]);

  return (
    <ol className="log" aria-live="polite">
      {turns.map((t) => (
        <li key={t.turnNumber}>
          {t.playerAction && <p className="player-action">{t.playerAction}</p>}
          {t.narration.split(/\n{2,}/).map((para, i) => (
            <p key={i} className="narration">
              {para}
            </p>
          ))}
        </li>
      ))}
      {pending && <li className="muted pending">The game master considers your move…</li>}
      <li ref={endRef} aria-hidden="true" className="log-end" />
    </ol>
  );
}
