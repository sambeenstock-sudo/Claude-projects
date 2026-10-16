import Anthropic from "@anthropic-ai/sdk";
import { betaZodOutputFormat } from "@anthropic-ai/sdk/helpers/beta/zod";
import { UniverseProfileSchema } from "@rpg/shared";
import type { AiServices, NarrationResult } from "./types.ts";
import { OPENING_PROMPT, PROFILE_SYSTEM_PROMPT, narratorSystemPrompt, profileUserPrompt } from "./prompts.ts";

export const MODEL = "claude-sonnet-5-5";
const HISTORY_WINDOW = 10;

// Server-side refusal fallback: if the model declines for policy reasons, the API
// retries on its default fallback model within the same call.
const FALLBACK = {
  betas: ["server-side-fallback-2026-07-01"],
  fallbacks: "default",
} satisfies Pick<Anthropic.Beta.MessageCreateParams, "betas" | "fallbacks">;

function textOf(content: Anthropic.Beta.BetaContentBlock[]): string {
  return content
    .filter((b): b is Anthropic.Beta.BetaTextBlock => b.type === "text")
    .map((b) => b.text)
    .join("")
    .trim();
}

/** The only place an Anthropic client is constructed. The API key never leaves the server. */
export function createAnthropicServices(apiKey: string): AiServices {
  const client = new Anthropic({ apiKey });

  return {
    async generateProfile(universe, feedback) {
      try {
        const response = await client.beta.messages.create({
          model: MODEL,
          max_tokens: 16000,
          system: PROFILE_SYSTEM_PROMPT,
          messages: [{ role: "user", content: profileUserPrompt(universe, feedback) }],
          output_config: { effort: "medium", format: betaZodOutputFormat(UniverseProfileSchema) },
          ...FALLBACK,
        });
        if (response.stop_reason === "refusal") {
          return { ok: false, reason: "The model declined to describe this universe." };
        }
        if (response.stop_reason === "max_tokens") {
          return { ok: false, reason: "The profile was cut off before it finished." };
        }
        try {
          return { ok: true, data: JSON.parse(textOf(response.content)), model: response.model };
        } catch {
          return { ok: false, reason: "The model returned malformed JSON." };
        }
      } catch (err) {
        return { ok: false, reason: describeError(err) };
      }
    },

    async narrate({ universe, profile, role, era, history, action }): Promise<NarrationResult> {
      const messages: Anthropic.Beta.BetaMessageParam[] = [];
      for (const turn of history.slice(-HISTORY_WINDOW)) {
        messages.push({ role: "user", content: turn.playerAction ?? OPENING_PROMPT });
        messages.push({ role: "assistant", content: turn.narration });
      }
      messages.push({ role: "user", content: action ?? OPENING_PROMPT });

      try {
        const response = await client.beta.messages.create({
          model: MODEL,
          max_tokens: 4000,
          system: narratorSystemPrompt(universe, profile, role, era),
          messages,
          output_config: { effort: "low" },
          ...FALLBACK,
        });
        if (response.stop_reason === "refusal") {
          return { ok: false, reason: "refusal", message: "The game master can't narrate that. Try a different action." };
        }
        const text = textOf(response.content);
        if (!text) return { ok: false, reason: "error", message: "The game master was silent. Try again." };
        return { ok: true, text };
      } catch (err) {
        return { ok: false, reason: "error", message: describeError(err) };
      }
    },
  };
}

function describeError(err: unknown): string {
  if (err instanceof Anthropic.AuthenticationError) return "The server's Anthropic API key was rejected.";
  if (err instanceof Anthropic.RateLimitError) return "Rate limited by the Anthropic API. Wait a moment and retry.";
  if (err instanceof Anthropic.APIConnectionError) return "Could not reach the Anthropic API.";
  if (err instanceof Anthropic.APIError) return `Anthropic API error (${err.status ?? "unknown"}).`;
  return "Unexpected error talking to the AI.";
}
