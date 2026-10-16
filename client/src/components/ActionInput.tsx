import { useState, type FormEvent, type KeyboardEvent } from "react";
import { ACTION_MAX_LENGTH } from "@rpg/shared";

interface Props {
  disabled: boolean;
  /** Resolves true when the action was accepted, so the draft can be cleared. */
  onSubmit: (action: string) => Promise<boolean>;
}

export function ActionInput({ disabled, onSubmit }: Props) {
  const [draft, setDraft] = useState("");

  async function submit(e?: FormEvent) {
    e?.preventDefault();
    const action = draft.trim();
    if (!action || disabled) return;
    if (await onSubmit(action)) setDraft("");
  }

  function onKeyDown(e: KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void submit();
    }
  }

  return (
    <form className="action-input" onSubmit={submit}>
      <label htmlFor="action" className="visually-hidden">What do you do?</label>
      <textarea
        id="action"
        rows={2}
        value={draft}
        maxLength={ACTION_MAX_LENGTH}
        placeholder="What do you do?"
        onChange={(e) => setDraft(e.target.value)}
        onKeyDown={onKeyDown}
      />
      <button type="submit" className="primary" disabled={disabled || !draft.trim()}>
        Act
      </button>
    </form>
  );
}
