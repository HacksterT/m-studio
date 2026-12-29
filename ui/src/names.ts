/** E05-S03b is scene 3b. The script's own name for it stays in small print, as messages use it. */
const ID = /E\d{2}-S0*(\d+[a-z]?)/g;

export const sceneName = (id: string) => id.replace(ID, "Scene $1");

/** A message with its scenes called what the page calls them. */
export const named = (text: string) => text.replace(ID, (_, n: string, at: number) => `${at === 0 ? "Scene" : "scene"} ${n}`);
