import { render, screen } from "@testing-library/react";

import { Logo } from "./Logo";
// The favicon the application serves, read as text so it can be held against the drawing above.
import icon from "../../public/logo.svg?raw";

describe("the logo", () => {
  it("draws the mark as one SVG, at the size it is asked for, with no bitmap", () => {
    render(<Logo title="Spendle" size={28} />);
    const mark = screen.getByRole("img", { name: "Spendle" });
    expect(mark.tagName.toLowerCase()).toBe("svg");
    expect(mark.getAttribute("width")).toBe("28");
    expect(mark.getAttribute("height")).toBe("28");
    expect(mark.querySelector("image")).toBeNull();
  });

  it("draws the two ribbon arms and the eye, coloured from the tokens", () => {
    render(<Logo title="Spendle" size={48} />);
    const mark = screen.getByRole("img", { name: "Spendle" });
    expect(mark.querySelectorAll("path")).toHaveLength(2);
    const eye = mark.querySelector("circle");
    expect(eye).not.toBeNull();
    expect(eye?.getAttribute("fill")).toContain("--color-logo-to");
    const stops = [...mark.querySelectorAll("stop")].map((stop) => stop.getAttribute("stop-color"));
    expect(stops[0]).toContain("--color-logo-from");
    expect(stops[1]).toContain("--color-logo-to");
  });

  it("is decoration when the wordmark stands beside it, so it is announced once", () => {
    render(<Logo size={28} />);
    expect(screen.queryByRole("img")).toBeNull();
  });

  it("draws the same mark as the favicon the application serves", () => {
    // Two files hold the mark: this component, and the SVG the browser loads as the icon. They must
    // be the same drawing, or the tab and the header would show different marks.
    render(<Logo title="Spendle" size={64} />);
    const mark = screen.getByRole("img", { name: "Spendle" });
    for (const path of [...mark.querySelectorAll("path")]) {
      const drawn = path.getAttribute("d");
      expect(drawn).not.toBeNull();
      expect(icon).toContain(`d="${String(drawn)}"`);
    }
    expect(icon).toContain("--color-logo-from");
    expect(icon).toContain("--color-logo-to");
  });
});
