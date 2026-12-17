/**
 * Plaid Link, stood in for: the window the browser would load from `cdn.plaid.com`, which a test
 * cannot run (`docs/mocks/phase-27-plaid/README.md`, decision 10).
 *
 * `appendChild` of the script is intercepted, so no address is fetched; the script's `onload` is called
 * as a browser would, after `window.Plaid` exists. What a test can then hold a page to is what it sends
 * to Link and what it does with the answer, which is all a page owns.
 */
export type TheLink = {
  /** Every script address a page asked the document to load. */
  scripts: string[];
  /** Every configuration `Plaid.create` was given. */
  created: { token: string }[];
  /** Ends the open Link as the member's success. */
  succeed: (publicToken: string, institutionName?: string) => void;
  /** Ends the open Link as the member closing it. */
  close: () => void;
};

export function standInForLink(): TheLink {
  const scripts: string[] = [];
  const created: { token: string }[] = [];
  let configuration: Parameters<NonNullable<Window["Plaid"]>["create"]>[0] | null = null;
  vi.spyOn(document.head, "appendChild").mockImplementation(<T extends Node>(node: T): T => {
    if (node instanceof HTMLScriptElement) {
      scripts.push(node.src);
      window.Plaid = {
        create: (given) => {
          configuration = given;
          created.push({ token: given.token });
          return { open: () => undefined };
        },
      };
      queueMicrotask(() => node.onload?.(new Event("load")));
    }
    return node;
  });
  return {
    scripts,
    created,
    succeed: (publicToken, institutionName) => {
      configuration?.onSuccess(
        publicToken,
        institutionName === undefined ? {} : { institution: { name: institutionName } },
      );
    },
    close: () => {
      configuration?.onExit(null, {});
    },
  };
}

export function removeTheLink(): void {
  vi.restoreAllMocks();
  delete window.Plaid;
}
