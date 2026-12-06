/**
 * First-run setup, the only page that answers while no household exists (`IDN-R01`).
 *
 * Two states and one form. The form asks for the four facts `IDN-R02` names, with the currency shown
 * as text because `IDN-R03` fixes it and a control that cannot be used explains nothing (decision 4
 * of the approved mock sheet). The state a later visitor meets is the page's own refusal:
 * `GET /api/setup` answers `setup_already_done` from the moment a household exists, and the screen
 * says so and offers the way to sign in rather than pretending the page is still open.
 *
 * A refused value is shown under the field the API named (`IDN-R05`, `IDN-S05` to `S07`), because
 * that is what a form is for; nothing about a refusal is guessed at here.
 */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState, type FormEvent, type JSX } from "react";
import { useNavigate } from "react-router";

import { ApiError } from "../../lib/api/client";
import { createHousehold, readSetupPage, type SetupSubmission } from "../../lib/api/identity";
import { AuthFrame } from "./AuthFrame";
import {
  AuthTitle,
  Banner,
  Button,
  Field,
  Panel,
  inputClass,
} from "../../components/ui/primitives";
import { SETUP_LANDING } from "./routes";
import { zoneNames } from "../../lib/zoneNames";

const DEFAULT_FIELDS: SetupSubmission = {
  household_name: "",
  time_zone: "",
  login_name: "",
  display_name: "",
  password: "",
};

export function SetupScreen(): JSX.Element {
  const navigate = useNavigate();
  const page = useQuery({ queryKey: ["setup-page"], queryFn: readSetupPage });
  const [fields, setFields] = useState<SetupSubmission>(DEFAULT_FIELDS);
  const create = useMutation({
    mutationFn: (submission: SetupSubmission) =>
      createHousehold(submission, page.data?.csrf_token ?? ""),
    onSuccess: () => {
      void navigate(SETUP_LANDING);
    },
  });
  // The zone the select is showing is the one that is submitted, whether or not the member touched
  // it: an untouched select must not send an empty zone.
  const householdZone = fields.time_zone === "" ? (page.data?.time_zone ?? "") : fields.time_zone;

  if (page.isPending) {
    return (
      <AuthFrame>
        <Panel>
          <span className="sr-only">Loading</span>
          <div className="skeleton h-6 w-48" aria-hidden="true" />
        </Panel>
      </AuthFrame>
    );
  }

  if (page.error instanceof ApiError && page.error.code === "setup_already_done") {
    return (
      <AuthFrame>
        <Panel>
          <AuthTitle>Spendle is already set up</AuthTitle>
          <Banner title="This instance holds one household, and setup closes as soon as it is created.">
            Sign in to continue, or ask an Owner of the household to invite you.
          </Banner>
          <div className="mt-6">
            <Button onClick={() => void navigate("/sign-in")}>Go to sign-in</Button>
          </div>
        </Panel>
      </AuthFrame>
    );
  }

  // Any other failure of the page read is said plainly rather than shown as an empty form: a form
  // whose default zone is "UTC" and whose household has no name is not a page anyone can use.
  if (page.error !== null && !(page.error instanceof ApiError)) {
    return (
      <AuthFrame>
        <Panel>
          <AuthTitle>Set up your household</AuthTitle>
          <Banner title="The setup page could not be read" tone="alert">
            {String((page.error as { message?: string }).message ?? page.error)}
          </Banner>
        </Panel>
      </AuthFrame>
    );
  }
  if (page.error instanceof ApiError && page.error.code !== "setup_already_done") {
    return (
      <AuthFrame>
        <Panel>
          <AuthTitle>Set up your household</AuthTitle>
          <Banner title={page.error.message} tone="alert" />
        </Panel>
      </AuthFrame>
    );
  }

  const mistake = create.error instanceof ApiError ? create.error : null;
  const errorFor = (field: string): string | null =>
    mistake !== null && mistake.field === field ? mistake.message : null;

  function change(next: Partial<SetupSubmission>): void {
    setFields((held) => ({ ...held, ...next }));
  }

  function submit(event: FormEvent<HTMLFormElement>): void {
    event.preventDefault();
    create.mutate({ ...fields, time_zone: householdZone });
  }

  return (
    <AuthFrame>
      <Panel>
        <AuthTitle>Set up your household</AuthTitle>
        <p className="mb-6 text-sm text-text-muted">
          This instance is new. Setup is the only page that answers until a household exists.
        </p>

        {mistake !== null && mistake.field === null ? (
          <div className="mb-6">
            <Banner title={mistake.message} tone="alert" />
          </div>
        ) : null}

        <form className="flex flex-col gap-4" onSubmit={submit}>
          <Field label="Household name" htmlFor="household-name" error={errorFor("household_name")}>
            <input
              className={inputClass(errorFor("household_name") !== null)}
              id="household-name"
              name="household_name"
              type="text"
              value={fields.household_name}
              onChange={(event) => change({ household_name: event.target.value })}
            />
          </Field>

          <Field
            label="Display time zone"
            htmlFor="household-zone"
            hint="Each member can choose their own zone later."
            error={errorFor("time_zone")}
          >
            <select
              className={inputClass(errorFor("time_zone") !== null)}
              id="household-zone"
              name="time_zone"
              value={householdZone}
              onChange={(event) => change({ time_zone: event.target.value })}
            >
              {zoneNames(page.data?.time_zone ?? "UTC").map((zone) => (
                <option key={zone} value={zone}>
                  {zone}
                </option>
              ))}
            </select>
          </Field>

          <div className="flex flex-col gap-1">
            <span className="text-sm font-semibold">Currency</span>
            {/* `IDN-R03`: one currency, and it is not selectable, so it is text with the reason. */}
            <span className="flex items-center gap-2 text-base">
              <span>US dollars ({page.data?.currency ?? "USD"})</span>
              <span className="rounded-full border border-line-strong px-2 py-0.5 text-xs text-text-muted">
                Fixed in this version
              </span>
            </span>
          </div>

          <Field
            label="Your login name"
            htmlFor="founder-login"
            hint="3 to 64 characters: letters, digits, dot, dash or underscore."
            error={errorFor("login_name")}
          >
            <input
              className={inputClass(errorFor("login_name") !== null)}
              id="founder-login"
              name="login_name"
              type="text"
              value={fields.login_name}
              onChange={(event) => change({ login_name: event.target.value })}
            />
          </Field>

          <Field
            label="Your display name"
            htmlFor="founder-display"
            error={errorFor("display_name")}
          >
            <input
              className={inputClass(errorFor("display_name") !== null)}
              id="founder-display"
              name="display_name"
              type="text"
              value={fields.display_name}
              onChange={(event) => change({ display_name: event.target.value })}
            />
          </Field>

          <Field
            label="Password"
            htmlFor="founder-password"
            hint="12 to 128 characters, and not your name."
            error={errorFor("password")}
          >
            <input
              className={inputClass(errorFor("password") !== null)}
              id="founder-password"
              name="password"
              type="password"
              value={fields.password}
              onChange={(event) => change({ password: event.target.value })}
            />
          </Field>

          <div className="mt-2">
            <Button type="submit" disabled={create.isPending}>
              Create the household
            </Button>
          </div>
        </form>
      </Panel>

      <p className="text-sm text-text-muted">
        Setup creates the household, you as its Owner and one signed-in session in a single
        transaction, so a half-made household cannot exist. If two setups are submitted at the same
        moment, exactly one succeeds.
      </p>
    </AuthFrame>
  );
}
