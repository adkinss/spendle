/**
 * The frame every screen before sign-in is drawn in: the brand, and one column the width of a form.
 *
 * It is the approved `auth` layout of `docs/mocks/phase-01-identity/identity.css` — setup, sign-in
 * and the two link pages all sit in it — and it carries no navigation, because none of these screens
 * is behind one: a member who cannot sign in has nothing to navigate to.
 */
import type { JSX, ReactNode } from "react";

import { Logo } from "../../app/Logo";

export function AuthFrame({ children }: { children: ReactNode }): JSX.Element {
  return (
    <div className="min-h-screen bg-bg p-6">
      <div className="mx-auto flex w-full max-w-lg flex-col gap-6">
        <span className="flex items-center gap-3">
          <Logo size={28} />
          <span className="text-lg font-semibold">Spendle</span>
        </span>
        {children}
      </div>
    </div>
  );
}
