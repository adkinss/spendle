/**
 * Whether the guide is hidden on this browser (`GST-R12`, `GST-R18`).
 *
 * The hiding is a way of looking at the application rather than a fact about the household, so it is
 * held in the browser and nowhere else — as the theme is (`SPD-R35`) — and it crosses no request at
 * all (`GST-S12`). One store answers every reader: the Dashboard's card and the member's menu entry
 * are drawn from the same answer, so a press in one place is seen by the other without a reload.
 *
 * **What hiding does and does not do** (`GST-R13`): it stops the card being drawn on this browser and
 * nothing else. It changes no account, no transaction, no bill and no rule, and the member's own menu
 * keeps its **Getting started** entry while a step is not done, because that entry is the way back.
 */
import { useSyncExternalStore } from "react";

export const GUIDE_HIDDEN_KEY = "spendle-guide-hidden";

const HIDDEN = "yes";

function fromStorage(): boolean {
  try {
    return window.localStorage.getItem(GUIDE_HIDDEN_KEY) === HIDDEN;
  } catch {
    return false; // storage is blocked: the guide is shown, and the choice is forgotten
  }
}

let hidden = fromStorage();
const listeners = new Set<() => void>();

function tell(): void {
  for (const one of listeners) {
    one();
  }
}

/** The one answer every reader shares, which is what `useSyncExternalStore` subscribes to. */
export function guideIsHidden(): boolean {
  return hidden;
}

function subscribe(listener: () => void): () => void {
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
  };
}

/** `GST-R12`: hide the guide on this browser, and remember it. */
export function hideGuide(): void {
  hidden = true;
  try {
    window.localStorage.setItem(GUIDE_HIDDEN_KEY, HIDDEN);
  } catch {
    // storage is blocked: it stays hidden for this page and is shown again on the next one
  }
  tell();
}

/** `GST-R12`: show it again — which is what opening the page does. */
export function showGuide(): void {
  hidden = false;
  try {
    window.localStorage.removeItem(GUIDE_HIDDEN_KEY);
  } catch {
    // as above
  }
  tell();
}

/** Whether the guide is hidden here, followed as it changes. */
export function useGuideHidden(): boolean {
  return useSyncExternalStore(subscribe, guideIsHidden, guideIsHidden);
}
