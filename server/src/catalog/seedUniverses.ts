import type { Genre } from "@rpg/shared";

export interface SeedUniverse {
  slug: string;
  name: string;
  genre: Exclude<Genre, "custom">;
  description: string;
}

export const SEED_UNIVERSES: SeedUniverse[] = [
  // Sci-fi
  { slug: "star-wars", name: "Star Wars", genre: "sci-fi", description: "A galaxy far, far away where Jedi and Sith battle over the Force amid rebellions, empires, and smugglers." },
  { slug: "star-trek", name: "Star Trek", genre: "sci-fi", description: "Starfleet explores strange new worlds, guided by diplomacy, science, and the Prime Directive." },
  { slug: "dune", name: "Dune", genre: "sci-fi", description: "Noble houses, desert Fremen, and the spice melange collide on the planet Arrakis." },
  { slug: "mass-effect", name: "Mass Effect", genre: "sci-fi", description: "A galactic civilization built on ancient mass relays faces the looming threat of the Reapers." },
  { slug: "the-expanse", name: "The Expanse", genre: "sci-fi", description: "Earth, Mars, and the Belt teeter on war as humanity colonizes the solar system and beyond." },
  { slug: "warhammer-40k", name: "Warhammer 40,000", genre: "sci-fi", description: "In the grim darkness of the far future, the Imperium of Man wages endless war." },
  { slug: "halo", name: "Halo", genre: "sci-fi", description: "Spartan super-soldiers and the UNSC fight the Covenant and uncover the secrets of the Forerunners." },
  { slug: "firefly", name: "Firefly", genre: "sci-fi", description: "A ragtag crew of a Firefly-class ship scrapes by on the frontier, dodging the Alliance and Reavers." },
  { slug: "battlestar-galactica", name: "Battlestar Galactica", genre: "sci-fi", description: "The last survivors of humanity flee the Cylons in search of the mythical planet Earth." },
  { slug: "doctor-who", name: "Doctor Who", genre: "sci-fi", description: "A time-travelling Time Lord and companions roam all of space and time in the TARDIS." },
  // Fantasy
  { slug: "lord-of-the-rings", name: "The Lord of the Rings", genre: "fantasy", description: "Middle-earth's free peoples resist Sauron as the One Ring threatens to bind them all." },
  { slug: "harry-potter", name: "Harry Potter", genre: "fantasy", description: "A hidden wizarding world of Hogwarts, the Ministry of Magic, and the war against Voldemort." },
  { slug: "the-witcher", name: "The Witcher", genre: "fantasy", description: "Monster-hunting witchers navigate a morally grey Continent of kings, mages, and curses." },
  { slug: "game-of-thrones", name: "A Song of Ice and Fire", genre: "fantasy", description: "Great houses of Westeros scheme for the Iron Throne while winter and dragons return." },
  { slug: "wheel-of-time", name: "The Wheel of Time", genre: "fantasy", description: "Channelers of the One Power prepare for the Last Battle as the Dragon is reborn." },
  { slug: "discworld", name: "Discworld", genre: "fantasy", description: "A flat world on the back of a giant turtle, full of wizards, witches, and satire." },
  { slug: "avatar-last-airbender", name: "Avatar: The Last Airbender", genre: "fantasy", description: "Benders of water, earth, fire, and air live in a world the Avatar must keep in balance." },
  { slug: "stormlight-archive", name: "The Stormlight Archive", genre: "fantasy", description: "On storm-scoured Roshar, Knights Radiant return as an ancient Desolation approaches." },
  // Superhero
  { slug: "mcu", name: "Marvel Cinematic Universe", genre: "superhero", description: "Avengers, mutants-to-be, and cosmic heroes defend Earth and the multiverse." },
  { slug: "dcu", name: "DC Universe", genre: "superhero", description: "Superman, Batman, Wonder Woman and the Justice League protect a world of gods and vigilantes." },
  { slug: "x-men", name: "X-Men", genre: "superhero", description: "Mutants feared and hated by humanity fight for coexistence under Professor X." },
  { slug: "the-boys", name: "The Boys", genre: "superhero", description: "Corporate-owned 'supes' abuse their power while a vigilante crew tries to take them down." },
  { slug: "invincible", name: "Invincible", genre: "superhero", description: "A teenage son of the planet's mightiest hero learns the brutal truth about his Viltrumite heritage." },
  { slug: "spider-verse", name: "Spider-Verse", genre: "superhero", description: "Spider-people from countless dimensions cross paths across the multiverse." },
  // Games
  { slug: "elder-scrolls", name: "The Elder Scrolls", genre: "game", description: "Tamriel's provinces, Daedric Princes, and dragonborn heroes shape an epic open world." },
  { slug: "fallout", name: "Fallout", genre: "game", description: "Vault dwellers emerge into a retro-futuristic post-nuclear American wasteland." },
  { slug: "dragon-age", name: "Dragon Age", genre: "game", description: "Thedas faces Blights, demons from the Fade, and the politics of mages and Templars." },
  { slug: "final-fantasy-xiv", name: "Final Fantasy XIV", genre: "game", description: "Warriors of Light defend Eorzea from primals, empires, and threats beyond the stars." },
  { slug: "cyberpunk-2077", name: "Cyberpunk 2077", genre: "game", description: "Mercenaries chase fame and chrome in Night City, ruled by megacorps and gangs." },
  { slug: "zelda", name: "The Legend of Zelda", genre: "game", description: "Link, Zelda, and Ganon's cycle of conflict plays out across the kingdom of Hyrule." },
  { slug: "bioshock", name: "BioShock", genre: "game", description: "Failed utopias—underwater Rapture and the sky city Columbia—hide plasmids and dark secrets." },
];
