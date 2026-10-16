import type { UniverseProfile } from "@rpg/shared";
import type { AiServices } from "./types.ts";

/** Deterministic profile used by tests and by AI_FAKE=1 offline dev. */
export function buildFakeProfile(name: string): UniverseProfile {
  return {
    name,
    canonConfidence: "medium",
    tone: { summary: `Adventurous and dramatic, in the style of ${name}.`, keywords: ["adventure", "drama"] },
    eras: [
      { name: "Early Age", period: "Before the conflict", summary: "A time of fragile peace." },
      { name: "Age of War", period: "During the conflict", summary: "Open war engulfs the realm." },
    ],
    factions: [
      { name: "The Wardens", alignment: "heroic", description: "Protectors of the common folk." },
      { name: "The Dominion", alignment: "villainous", description: "An expanding empire." },
      { name: "The Free Traders", alignment: "neutral", description: "Merchants who serve any side." },
    ],
    locations: [
      { name: "Capital City", type: "city", description: "Seat of power and intrigue." },
      { name: "The Outer Wilds", type: "wilderness", description: "Untamed frontier lands." },
      { name: "The Old Ruins", type: "ruins", description: "Remnants of a forgotten civilization." },
    ],
    powerSystem: {
      name: "The Gift",
      description: "A rare inborn talent for shaping the world.",
      rules: ["Must be trained to be controlled"],
      limitations: ["Exhausts the user"],
    },
    playableRoles: [
      { name: "Scout", description: "A quick and observant explorer.", suggestedEra: null },
      { name: "Warden Recruit", description: "A new member of the Wardens.", suggestedEra: "Age of War" },
      { name: "Trader", description: "A merchant with connections everywhere.", suggestedEra: null },
    ],
    canonCharacters: [
      { name: "Captain Aren", role: "Warden leader", era: "Age of War", description: "A stern but fair commander." },
      { name: "Empress Vaal", role: "Ruler of the Dominion", era: null, description: "Ambitious and cunning." },
      { name: "Old Mira", role: "Sage", era: "Early Age", description: "Keeper of forgotten lore." },
    ],
  };
}

export function createFakeServices(): AiServices {
  return {
    async generateProfile(universe) {
      return { ok: true, data: buildFakeProfile(universe.name), model: "fake" };
    },
    async narrate({ profile, role, era, action, history }) {
      const scene = action
        ? `You attempt to ${action.replace(/[.!?]+$/, "")}. The world of ${profile.name} reacts.`
        : `You stand in ${profile.locations[0]?.name ?? "an unknown place"} as a ${role} in the ${era}.`;
      return { ok: true, text: `${scene} (fake narration #${history.length})` };
    },
  };
}
