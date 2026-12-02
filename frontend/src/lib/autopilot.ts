// "Autopilot" = the user asked us to carry on without stopping at the script check.
// Stored in localStorage so it survives refreshes and works even if the tab is reopened.

const key = (episodeId: number) => `dramzen:autopilot:${episodeId}`;

export function setAutopilot(episodeId: number, on: boolean) {
  try {
    if (on) localStorage.setItem(key(episodeId), "1");
    else localStorage.removeItem(key(episodeId));
  } catch {
    /* storage may be unavailable — autopilot just won't persist */
  }
}

export function getAutopilot(episodeId: number): boolean {
  try {
    return localStorage.getItem(key(episodeId)) === "1";
  } catch {
    return false;
  }
}
