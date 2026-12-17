"""styles.py - the video styles a channel can pick. Each animated one is drawn by anim/styles/<id>.js.

"photo" is the old look (AI pictures with slow zooms, needs the Cloudflare key). Every other style is
code-drawn animation rendered in Chrome: no pictures, no keys, nothing downloaded.
"""

STYLES = [
    {"id": "blockcity", "name": "Block City 3D", "desc": "A real 3D town: blocky characters walk, wave and react on lively streets, with floating cards and numbers.",
     "tone": "A tiny story set in a town: characters who live there run into the fact. Light, fun, a little dramatic. Use 'character', 'compare' and 'place' scenes often."},
    {"id": "softsky", "name": "Soft 3D · Sky", "desc": "Clean studio look: lit 3D objects on pedestals, a simple rounded host. Light blue.",
     "tone": "Clean, calm and confident, like a premium explainer. Short clear sentences."},
    {"id": "softlilac", "name": "Soft 3D · Lilac", "desc": "The clean 3D studio look in soft purple.",
     "tone": "Clean, calm and confident, like a premium explainer. Short clear sentences."},
    {"id": "softpeach", "name": "Soft 3D · Peach", "desc": "The clean 3D studio look in warm peach.",
     "tone": "Clean, calm and confident, like a premium explainer. Short clear sentences."},
    {"id": "softmint", "name": "Soft 3D · Mint", "desc": "The clean 3D studio look in fresh mint.",
     "tone": "Clean, calm and confident, like a premium explainer. Short clear sentences."},
    {"id": "softnight", "name": "Soft 3D · Night", "desc": "The clean 3D studio look on a dark navy stage with gold accents.",
     "tone": "Clean, calm and confident, like a premium explainer. Short clear sentences."},
    {"id": "explainer", "name": "Explainer", "desc": "Clean flat shapes, a friendly host, rounded labels.",
     "tone": "Clear and friendly, like a good teacher. Plain words."},
    {"id": "cutaway", "name": "Cutaway", "desc": "Hand-drawn ink on notebook paper; a lens slices things open to show the inside.",
     "tone": "Curious and hands-on: show what is INSIDE things. Use icon2 for what the lens reveals inside the object."},
    {"id": "entropy", "name": "Entropy", "desc": "Glowing neon on black, particles snap into shapes, glitch cuts.",
     "tone": "Mind-bending and slightly ominous, science-y. Short punchy sentences."},
    {"id": "blocktown", "name": "Block world", "desc": "A world made of cubes with a blocky hero and pixel-art props.",
     "tone": "Playful, gamer-friendly, like explaining to a friend while playing a building game."},
    {"id": "pov", "name": "POV: You Decide", "desc": "Second person. Two choice cards, a countdown, a tap, a vote bar.",
     "tone": "Written to the viewer as 'you' in a situation. Use at least two 'choice' scenes where the viewer is asked to pick (label/label2 are the options, pick is the right one: 1 or 2)."},
    {"id": "townfable", "name": "Town Fable", "desc": "A picture-book town, told like a short bedtime story.",
     "tone": "A tiny story: open with a character in a small town who meets the fact. Warm, gentle narrator."},
    {"id": "whatif", "name": "What If", "desc": "Big hypothetical scenarios over a turning planet in space.",
     "tone": "Open with a 'What if...' question and walk through the consequences step by step, using real science."},
    {"id": "motiondoc", "name": "Motion Doc", "desc": "Documentary motion graphics: evidence frames, typewriter labels, film grain.",
     "tone": "Serious documentary narrator. Dates, places and numbers where they are real and checkable."},
    {"id": "toonstory", "name": "Toon Story", "desc": "A bouncy cartoon hero, thick outlines, comic bursts.",
     "tone": "Energetic cartoon storytelling with a hero who reacts to every fact. Fun and fast."},
    {"id": "photo", "name": "Picture slideshow", "desc": "The old look: AI pictures with slow zooms (needs the Cloudflare key).",
     "tone": ""},
]
IDS = {s["id"] for s in STYLES}
DEFAULT = "blockcity"

ICONS = ["brain", "heart", "clock", "money", "coin", "earth", "planet", "sun", "moon", "star", "fish", "shark", "tree",
         "house", "car", "phone", "skull", "bolt", "drop", "fire", "book", "eye", "rocket", "question", "bone", "apple",
         "bed", "dna", "virus", "mountain", "gem", "crown", "ghost", "bug", "cat", "dog", "bird", "atom", "magnet",
         "trophy", "check", "cross", "warning", "person", "food", "water", "snow", "map", "lock", "gift", "hourglass",
         "chart", "cloud", "baby", "muscle", "tooth", "lungs", "bacteria", "volcano", "ship", "sword", "castle"]
KINDS = ["character", "object", "number", "compare", "choice", "list", "place"]
MOODS = ["happy", "shocked", "scared", "thinking", "sad", "cool", "angry"]
PLACES = ["city", "ocean", "space", "forest", "home", "lab", "desert", "night", "sky", "body", "school"]


def get(sid):
    return next((s for s in STYLES if s["id"] == sid), next(s for s in STYLES if s["id"] == DEFAULT))


def of_channel(ch):
    return ch.get("style") if ch.get("style") in IDS else DEFAULT


def animated(sid):
    return sid != "photo"


def suggest(existing):
    """New channels start in the default style (Block City 3D); change it per channel any time."""
    return DEFAULT


ANIM_RULES = """Each scene also has an "anim": how the animation shows that moment. Fields:
  "kind": one of {kinds}
     character = the host reacts (use mood + optional icon in a bubble); object = one big thing on screen;
     number = a real number from the "say" counts up (put it in "number", e.g. "400 years");
     compare = two things side by side (icon/label vs icon2/label2); choice = viewer picks one of two (add "pick": 1 or 2);
     list = 2-3 items (put them in "items": [{{"icon":..,"label":..}}]); place = the host walks through a setting.
  "icon" (and "icon2", and each list item's icon) must show EXACTLY the thing being said. Use a name from this list
     only when it is that exact thing: {icons}
     Otherwise use ONE emoji that is that exact thing (e.g. "🐙" octopus, "🫀" real heart, "🦴" skeleton bone, "🍕" pizza,
     "🧊" ice cube, "🐜" ant, "🌋" volcano, "🧬" DNA, "🎮" video game). Never a loosely related icon: no "brain" for
     feelings or habits, no "person" for a specific animal, no "question" when a real object fits. Emoji only for things,
     animals, food, places and body parts - never a flag, face or hand gesture.
  "label"/"label2": 1-3 words. "mood": one of {moods}. "place": one of {places}.
  Use at least 4 different kinds across the scenes and start with "character" or "number". Never invent a number for "number".""".format(
    kinds=", ".join(KINDS), icons=", ".join("muscle (a dumbbell)" if i == "muscle" else i for i in ICONS), moods=", ".join(MOODS), places=", ".join(PLACES))
