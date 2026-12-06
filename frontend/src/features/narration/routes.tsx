/**
 * The narration area's addresses.
 *
 * One screen, and it is a section of Settings: `settings.html` draws Narration between Connections and
 * Categories, because those are the two things this instance talks to outside the household and this is
 * the second of them. The call records are a panel of that page rather than a screen of their own
 * (`calls.html`'s own answer to the folder's third question), so there is nothing else to route to.
 */
import type { RouteObject } from "react-router";

import { screenRoute } from "../../app/screenRoute";
import { NarrationScreen } from "./NarrationScreen";

/** `/settings/narration`: the four settings of `LLM-R03`, and the record each call leaves. */
export const narrationRoutes: RouteObject[] = [screenRoute("narration", <NarrationScreen />)];
