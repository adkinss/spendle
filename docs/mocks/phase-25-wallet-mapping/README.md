# Phase 25 mocks — the wallet a mapping creates

These are the drawings of phase 25 (D71). **Drafted on 2026-12-14 and awaiting the user's approval**, which
is the gate before any UI test or UI code (`.clinerules` section 7). The words they need in `specs/` are the
amendment `docs/amendments/003-simplefin-a-wallet-a-mapping-creates.md`, drafted the same day and not applied
yet.

The finding behind both is the household's own: one real Venmo statement imported on 2026-12-14 left the Venmo
balance typed `CHECKING`, so phase 22's paid-through rules (`ACC-R72`) had no wallet to pair with, the review
page offered nothing, and one $576 payment counted twice — once as the bank's spending and once as the Venmo
payment. It is the first item of `docs/research/venmo.md` section 5, found by the manual check of
`docs/operations.md` section 13.

Every page loads the sheets the approved connections pages load (`../phase-21-connections/change.css`, the
PayPal phase's `../phase-23-paypal/change.css` and the Venmo phase's `../phase-24-venmo/change.css`) and the
sheets they build on. `change.css` here adds one rule: the border of the form this page is about.

**Every name, amount and date on this page is made up.** None comes from the statement the household
supplied; that file gave the layout and the column names, and nothing else of it is drawn.

## 1. The pages, and the spec ids each one shows

| Page | What it draws | Spec ids |
|---|---|---|
| `map-wallet.html` | Edit on a Venmo connection with the mapping form open for the one balance it reports: the *Type* field stated as **Wallet** with the reason under it and no select to change it; the reported balance not yet added, with Add and Ignore; and, beside it, the same form on a SimpleFIN connection, where the type stays the member's own answer | `SYN-R15` (restated), `VNM-R02`, `VNM-S03`, `VNM-S17`, `PPL-R04`, `PPL-S26` |

`mock25-render2` → `finished name=mock25-render2 exit=0 seconds=10 lines=25`, one page, three captures
(`map-wallet.png`, `map-wallet.frame.png`, `map-wallet.phone.png`), read rather than assumed: the panel lists
the one reported balance as *Not added*, the form's *Type* stands as the word **Wallet** on the input band's
own line with the reason beneath it, and the bank's form beside it keeps a select. The breadcrumb and the
*View* button lead to the approved pages in `../phase-24-venmo/`, so the links are real.

## 2. What the drawing decides, each one the review may move

1. **The type is a word and not a select.** For a connection whose one reported account is the balance at a
   payment service the type is `WALLET` (`VNM-R02`, `PPL-R04`), so a select would offer answers the API
   refuses. The field states the word and says why.
2. **The reason stands under the field, as any hint does.** It says what a wallet is for — it is what a
   transfer to the bank is linked against — so a member reading the page learns why the choice is gone. If
   the review would rather say less, the sentence is the review's to shorten.
3. **The bank's form stands beside it, unchanged.** A SimpleFIN connection reports accounts of several kinds
   and its type stays the member's answer (`SYN-R15`), so the sheet draws both forms at once rather than
   asking a reader to remember the other one.
4. **No refusal is drawn.** With the type a word there is nothing in the form to refuse; the sentence the API
   answers a client with is the amendment's section 3, and no screen shows it.
5. **An account already typed is not drawn.** An instance that mapped a wallet service before this change
   keeps its account typed `CHECKING`, because no act changes a type afterwards (the amendment's choice 2).
   The household's own two accounts were retyped by hand on 2026-12-14. An act that could do it would be a
   drawing and an amendment of its own.
