/**
 * The signed-in member's own menu, at the header's end
 * (`docs/amendments/000-vision-shell-header-and-user-menu.md`, drawn in
 * `docs/mocks/phase-11-shell-header/`).
 *
 * Its button carries the member's display name in words (`SPD-R37`), with a disclosure caret, and the
 * panel it opens holds the things a member reaches for about themselves: **Getting started** — the
 * guide, while it has a step that is not done (`GST-R11`) — Settings, the link that opened the rail's
 * last entry, wearing the same settings glyph and going to the same `/settings`, and Sign out
 * (`IDN-R36`). Settings is here and nowhere else: it is not a sixth destination in the money
 * navigation (the amendment's decision 1). The page's own Sign out under Settings → Profile & sessions
 * is untouched; this is a second, nearer way to the same act.
 *
 * The name is read through `useViewer` (`IDN-R48`), and it is **never guessed**: while `/api/me` has
 * not answered the button shows the loading shape and names itself "Your account", and it says the same
 * when the read failed, because no name may be invented (`SPD-R25`).
 *
 * What closes it: the button again, either item being chosen, the Escape key, and a click outside it.
 * The application's three dialogs deliberately have none of that (decision 6 of the `002` amendment of
 * 2026-12-07). A menu is not a dialog and there is only one of it, and a disclosure that cannot be
 * dismissed without hunting for its button is a menu a member fights — so this one is dismissible, and
 * that is a choice recorded here rather than an oversight.
 *
 * **Deliberately not `role="menu"`.** That role promises arrow-key navigation and a focus that stays
 * inside the panel, and neither is implemented here; the two items are an ordinary link and an ordinary
 * button, reached with Tab, which is what `aria-expanded`/`aria-controls` describe honestly.
 */
import { useEffect, useRef, useState, type JSX } from "react";
import { Link } from "react-router";

import { GETTING_STARTED_PATH } from "../features/getting-started/routes";
import { useGuide } from "../features/getting-started/useGuide";
import { useSignOut } from "../features/identity/useSignOut";
import { useViewer } from "../features/identity/useViewer";
import { CaretGlyph, SettingsGlyph } from "./icons";

const BUTTON = "flex items-center gap-2 rounded-md border px-3 py-2 text-sm";
const ITEM = "flex items-center gap-2 rounded-md px-3 py-2 text-sm text-text";

export function UserMenu(): JSX.Element {
  const viewer = useViewer();
  const [open, setOpen] = useState(false);
  const held = useRef<HTMLDivElement>(null);
  const name = viewer.data?.member.display_name ?? null;
  // `GST-R11`: one entry while the guide has a step that is not done, read only while the menu is
  // open so an ordinary page load costs nothing. The guide is not drawn for a Viewer (`GST-R07`).
  const guide = useGuide(open);

  // `IDN-R59`: one way out, shared with the Sign out beside the sessions of Profile & sessions.
  const leave = useSignOut();

  // A click outside the menu, and Escape, close it. The listeners are added only while it is open.
  useEffect(() => {
    if (!open) {
      return;
    }
    function onPointerDown(event: MouseEvent): void {
      if (held.current !== null && !held.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }
    function onKeyDown(event: KeyboardEvent): void {
      if (event.key === "Escape") {
        setOpen(false);
      }
    }
    document.addEventListener("mousedown", onPointerDown);
    document.addEventListener("keydown", onKeyDown);
    return () => {
      document.removeEventListener("mousedown", onPointerDown);
      document.removeEventListener("keydown", onKeyDown);
    };
  }, [open]);

  return (
    <div className="relative" ref={held}>
      <button
        type="button"
        aria-expanded={open}
        aria-controls="user-menu"
        onClick={() => setOpen((was) => !was)}
        className={`${BUTTON} ${open ? "border-accent-text text-accent-text" : "border-line-strong text-text"}`}
      >
        {name === null ? (
          <>
            <span className="skeleton inline-block h-4 w-20 rounded-sm" aria-hidden="true" />
            <span className="sr-only">Your account</span>
          </>
        ) : (
          <span className="font-semibold">{name}</span>
        )}
        <span className="text-text-muted" aria-hidden="true">
          <CaretGlyph />
        </span>
      </button>

      {open ? (
        <div
          id="user-menu"
          className="absolute top-[calc(100%+0.5rem)] right-0 z-30 flex min-w-[13rem] flex-col gap-1 rounded-md border border-line-strong bg-surface-high p-2 shadow-md"
        >
          {/* `GST-R11`: the guide's own entry, first, while a step is not done. It stays while the
              guide is hidden, because it is the way back to the page (`GST-R12`). */}
          {guide.maySee && !guide.allDone ? (
            <Link className={ITEM} to={GETTING_STARTED_PATH} onClick={() => setOpen(false)}>
              Getting started
            </Link>
          ) : null}
          {/* The link the rail's settings entry became: the same glyph, the same address. */}
          <Link className={ITEM} to="/settings" onClick={() => setOpen(false)}>
            <SettingsGlyph size={18} />
            Settings
          </Link>
          <span className="my-1 h-px bg-line" aria-hidden="true" />
          <button
            type="button"
            disabled={leave.isPending}
            className={`${ITEM} text-left disabled:opacity-60`}
            onClick={() => {
              setOpen(false);
              leave.mutate();
            }}
          >
            Sign out
          </button>
        </div>
      ) : null}
    </div>
  );
}
