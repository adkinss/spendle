/**
 * Plaid Link, loaded on demand and opened for one link token (`PLD-R05`).
 *
 * **Link's script is loaded only after the server has answered with a link token**, and by no page but
 * the two that open Link: the Plaid page and Edit's *Reconnect with Plaid*. Nothing is loaded when a
 * page is drawn (`PLD-S06`), so a household that never connects a bank never contacts `cdn.plaid.com`.
 * The Content Security Policy allows that one address and no other outside source (`OPS-R39`).
 *
 * Link runs in Plaid's own frame, so this module can only say what it sends to Link and what it does
 * with the answer. It stores nothing: the public token it receives is handed to its caller and goes to
 * the server once (`PLD-R07`).
 */

/** The one address Link's script is loaded from (`PLD-R05`). */
export const LINK_SCRIPT = "https://cdn.plaid.com/link/v2/stable/link-initialize.js";

type LinkMetadata = { institution?: { name?: string | null } | null };

type LinkHandler = { open: () => void; destroy?: () => void };

type LinkConfiguration = {
  token: string;
  onSuccess: (publicToken: string, metadata: LinkMetadata) => void;
  onExit: (error: unknown, metadata: unknown) => void;
};

declare global {
  interface Window {
    Plaid?: { create: (configuration: LinkConfiguration) => LinkHandler };
  }
}

/** What a closed or finished Link came to, which is all a page needs to know. */
export type LinkResult =
  | { kind: "success"; publicToken: string; institutionName: string | null }
  | { kind: "closed" };

/** Loads Link's script once, or finds it already loaded. A script that cannot load is an error. */
function loadLink(): Promise<NonNullable<Window["Plaid"]>> {
  const present = window.Plaid;
  if (present !== undefined) {
    return Promise.resolve(present);
  }
  return new Promise((resolve, reject) => {
    const script = document.createElement("script");
    script.src = LINK_SCRIPT;
    script.async = true;
    script.onload = () => {
      const loaded = window.Plaid;
      if (loaded === undefined) {
        reject(new Error("Plaid's window did not start."));
        return;
      }
      resolve(loaded);
    };
    script.onerror = () => {
      reject(new Error("Plaid's window could not be loaded."));
    };
    document.head.appendChild(script);
  });
}

/**
 * Opens Link for one link token and answers when it ends: with the public token on success, or
 * `closed` when the member leaves it, which sends nothing anywhere (`PLD-S09`).
 */
export async function openLink(linkToken: string): Promise<LinkResult> {
  const plaid = await loadLink();
  return await new Promise<LinkResult>((resolve) => {
    const handler = plaid.create({
      token: linkToken,
      onSuccess: (publicToken, metadata) => {
        resolve({
          kind: "success",
          publicToken,
          institutionName: metadata.institution?.name ?? null,
        });
        handler.destroy?.();
      },
      onExit: () => {
        resolve({ kind: "closed" });
        handler.destroy?.();
      },
    });
    handler.open();
  });
}
