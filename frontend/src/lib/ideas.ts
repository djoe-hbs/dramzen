export interface IdeaCharacter {
  name: string;
  look_description: string;
}

export interface DramaIdea {
  genre: string;
  title: string;
  premise: string;
  characters: IdeaCharacter[];
}

export const GENRES: { id: string; label: string; emoji: string }[] = [
  { id: "Romance", label: "Romance", emoji: "💕" },
  { id: "Thriller", label: "Thriller", emoji: "🕵️" },
  { id: "Mystery", label: "Mystery", emoji: "🔍" },
  { id: "Sci-Fi", label: "Sci-Fi", emoji: "🚀" },
  { id: "Fantasy", label: "Fantasy", emoji: "🐉" },
  { id: "Comedy", label: "Comedy", emoji: "😂" },
];

const IDEAS: DramaIdea[] = [
  {
    genre: "Romance",
    title: "The Last Train Home",
    premise:
      "Two strangers keep meeting on the same late-night train, each hiding why they never get off at their stop. Every ride brings them closer — and closer to a secret that could break their hearts.",
    characters: [
      {
        name: "Mira",
        look_description:
          "Young woman, curly dark hair, mustard scarf, warm brown eyes, soft golden train-window light",
      },
      {
        name: "Jonah",
        look_description:
          "Tall man, rumpled navy coat, kind tired eyes, short messy hair, carries a worn sketchbook",
      },
    ],
  },
  {
    genre: "Romance",
    title: "Second Chance Café",
    premise:
      "A burnt-out chef returns to her hometown to save her late grandmother's café, only to find her first love is the new owner of the bakery next door.",
    characters: [
      {
        name: "Elena",
        look_description:
          "Woman in her 30s, apron over a denim shirt, hair in a messy bun, flour on her cheek, warm smile",
      },
      {
        name: "Marco",
        look_description:
          "Broad-shouldered baker, rolled-up sleeves, short dark beard, friendly amber eyes",
      },
    ],
  },
  {
    genre: "Thriller",
    title: "Neon Ledger",
    premise:
      "Two estranged hackers uncover a citywide blackmail syndicate hidden inside a bank's old ledger system — and the syndicate already knows their names.",
    characters: [
      {
        name: "Elena",
        look_description:
          "Silver bob haircut, charcoal trench coat, sharp cyan eyes, moody neon rim lighting",
      },
      {
        name: "Marcus",
        look_description:
          "Weathered leather jacket, short dark beard, amber gaze, intense expression",
      },
    ],
  },
  {
    genre: "Thriller",
    title: "Seven Minutes Past Midnight",
    premise:
      "A night-shift nurse realises the same stranger appears in every emergency room she works at — always seven minutes before disaster strikes.",
    characters: [
      {
        name: "Priya",
        look_description:
          "Woman in blue scrubs, long black braid, determined dark eyes, hospital fluorescent lighting",
      },
      {
        name: "The Stranger",
        look_description:
          "Man in a grey raincoat, pale face, calm unreadable expression, always half in shadow",
      },
    ],
  },
  {
    genre: "Mystery",
    title: "The Lighthouse Letters",
    premise:
      "A young archivist inherits a lighthouse and finds letters addressed to her — written decades before she was born — each one predicting a day in her life.",
    characters: [
      {
        name: "Clara",
        look_description:
          "Young woman, round glasses, cream knit sweater, auburn hair, misty seaside light",
      },
      {
        name: "Old Tomas",
        look_description:
          "Elderly fisherman, white beard, yellow rain jacket, weathered kind face",
      },
    ],
  },
  {
    genre: "Mystery",
    title: "Room 1408",
    premise:
      "A hotel concierge discovers that guests who stay in Room 1408 always check out with someone else's memories — and one guest has just checked in with hers.",
    characters: [
      {
        name: "Daniel",
        look_description:
          "Concierge in a burgundy uniform, neat slicked hair, polite smile hiding worry",
      },
      {
        name: "Ms. Okafor",
        look_description:
          "Elegant woman in an emerald dress, silver earrings, calm piercing gaze",
      },
    ],
  },
  {
    genre: "Sci-Fi",
    title: "Orbit of Strangers",
    premise:
      "On a tiny space station with a crew of three, a signal arrives from Earth in the voice of the commander's daughter — who passed away ten years ago.",
    characters: [
      {
        name: "Commander Ayla",
        look_description:
          "Woman in a white-and-orange flight suit, short cropped hair, steady eyes, cool station lighting",
      },
      {
        name: "Kit",
        look_description:
          "Young engineer, oversized headphones, tool belt, freckles, curious wide eyes",
      },
    ],
  },
  {
    genre: "Sci-Fi",
    title: "Memory Market",
    premise:
      "In a future city where memories are bought and sold, a street vendor finds one memory that nobody should ever have: a crime that hasn't happened yet.",
    characters: [
      {
        name: "Zed",
        look_description:
          "Street vendor with a glowing teal visor, patched jacket, quick grin, neon market lights",
      },
      {
        name: "Inspector Rhea",
        look_description:
          "Sleek black coat, silver hair tied back, cybernetic left eye, stern expression",
      },
    ],
  },
  {
    genre: "Fantasy",
    title: "The Dragon's Apprentice",
    premise:
      "A village baker's daughter accidentally hatches the last dragon egg and must hide the tiny dragon from the royal guard while learning to be its guardian.",
    characters: [
      {
        name: "Wren",
        look_description:
          "Teen girl, flour-dusted apron, braided chestnut hair, brave bright eyes, storybook village backdrop",
      },
      {
        name: "Ember",
        look_description:
          "Tiny copper dragon, emerald eyes, curious expression, warm glowing scales",
      },
    ],
  },
  {
    genre: "Fantasy",
    title: "Moonlit Bargain",
    premise:
      "A young witch trades a year of her life to a mysterious fox spirit for one wish — then discovers the fox has been granting wishes in her family for generations.",
    characters: [
      {
        name: "Isla",
        look_description:
          "Young witch, deep violet cloak, silver moon pendant, windswept black hair, soft moonlight",
      },
      {
        name: "Kitsu",
        look_description:
          "Elegant white fox spirit with nine tails, glowing gold eyes, mischievous smile",
      },
    ],
  },
  {
    genre: "Comedy",
    title: "Office Ghost",
    premise:
      "A stressed marketing manager discovers the ghost haunting her office is even more terrified of Monday meetings than she is — and they team up to survive them.",
    characters: [
      {
        name: "Dana",
        look_description:
          "Woman in a blazer with coffee-stained sleeve, curly hair clip askew, wide exhausted eyes",
      },
      {
        name: "Gerald the Ghost",
        look_description:
          "Translucent ghost in a 1980s suit and tie, big mustache, nervous apologetic expression",
      },
    ],
  },
  {
    genre: "Comedy",
    title: "Wedding Crashers Anonymous",
    premise:
      "A support group for people who keep accidentally crashing weddings finally attends one on purpose — and it turns out to be the wrong wedding. Again.",
    characters: [
      {
        name: "Sam",
        look_description:
          "Man in a slightly-too-big rented tuxedo, sweaty forehead, hopeful grin",
      },
      {
        name: "Bea",
        look_description:
          "Woman in a bright yellow dress, oversized flower in her hair, confident mischievous smirk",
      },
    ],
  },
];

/** Pick a random idea (optionally from one genre), avoiding the last one shown. */
export function pickIdea(genre?: string | null, avoidTitle?: string): DramaIdea {
  const pool = IDEAS.filter(
    (i) => (!genre || i.genre === genre) && i.title !== avoidTitle
  );
  const list = pool.length ? pool : IDEAS;
  return list[Math.floor(Math.random() * list.length)];
}

/** Make a friendly title from free-text when the user doesn't type one. */
export function titleFromPremise(premise: string): string {
  const words = premise
    .replace(/[^\p{L}\p{N}\s'-]/gu, "")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 4);
  if (!words.length) return "Untitled Drama";
  return words.map((w) => w[0].toUpperCase() + w.slice(1)).join(" ");
}
