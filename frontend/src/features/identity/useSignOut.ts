/**
 * The one way out (`IDN-R59`).
 *
 * Two controls offer it — the member's own menu at the header's end, and the *Sign out* beside the
 * sessions of Settings → Profile & sessions — and before this they were two mutations with two
 * behaviours: the menu went to the sign-in page, and the page's button ended the session and left the
 * member sitting on a screen whose every read was now refused. They are one hook now, so they cannot
 * drift apart again.
 *
 * Signing out does three things: it ends the session (`IDN-R36`), it discards everything the
 * application has cached, and it goes to the sign-in page. The cache matters as much as the session:
 * leaving it would mean the next member to sign in at this browser could be shown a figure read for
 * the member who left. What is *not* remembered is a page to return to — signing out is not a
 * redirect, and whoever signs in next should land on the Dashboard rather than on the last member's
 * last screen.
 */
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useNavigate } from "react-router";

import { signOut } from "../../lib/api/identity";
import { SIGN_IN } from "../../lib/auth/returnTo";

export function useSignOut(): ReturnType<typeof useMutation<void, Error, void>> {
  const client = useQueryClient();
  const navigate = useNavigate();

  return useMutation<void, Error, void>({
    mutationFn: () => signOut(),
    onSuccess: () => {
      client.clear();
      // `replace`, because the page the member signed out from is not somewhere to come back to.
      void navigate(SIGN_IN, { replace: true });
    },
  });
}
