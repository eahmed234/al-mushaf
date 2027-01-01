/**
 * Installing the site from the page itself, on the front page (landing.ts) and in the Settings of the app's page (web.ts);
 * the phone app has none of it (test/install.test.ts). A browser that can install says so by an event, which is kept and
 * answered by a press. iPhone and iPad have no such event: there a press shows the steps, which the reader takes himself.
 *
 * In the markup, all `hidden` as written, so that with no script nothing is shown that cannot work: a button is
 * `[data-install]`, names its line of steps by `aria-controls` (`[data-install-steps]`), and a block that only holds them
 * is `[data-install-box]`. Every failure is silent: the page reads the same without this. No import, so that the front
 * page pays for this file alone.
 */

/** What is known of the browser and of how the page runs. */
export interface Here { standalone: boolean; prompted: boolean; userAgent: string; platform: string; touchPoints: number }
/** The browser's own prompt, the steps of iPhone and iPad, or no way. */
export type Way = "prompt" | "steps" | "none";

export function wayToInstall(here: Here): Way {
  if (here.standalone) return "none";
  if (here.prompted) return "prompt";
  // (an iPad's Safari calls itself a Mac; a Mac has no touch screen)
  return /iPhone|iPad|iPod/.test(here.userAgent) || (here.platform === "MacIntel" && here.touchPoints > 1) ? "steps" : "none";
}

/** The event a browser that can install sends (`beforeinstallprompt`); its prompt is shown once. */
interface Asked extends Event { prompt(): Promise<unknown> }

/** Takes up the page's buttons. `installed`: what to do once the browser says the site is installed. */
export function wireInstall(win: Window, installed: () => void = () => {}): void {
  try {
    const doc = win.document, nav = win.navigator as Navigator & { standalone?: boolean };
    const buttons = [...doc.querySelectorAll<HTMLElement>("[data-install]")];
    const boxes = [...doc.querySelectorAll<HTMLElement>("[data-install-box]")];
    const standalone = nav.standalone === true || win.matchMedia("(display-mode: standalone)").matches;
    let kept: Asked | null = null, done = false;
    const way = (): Way => (done ? "none" : wayToInstall({ standalone, prompted: !!kept, userAgent: nav.userAgent, platform: nav.platform, touchPoints: nav.maxTouchPoints }));
    const stepsOf = (button: HTMLElement) => doc.getElementById(button.getAttribute("aria-controls") ?? "");
    const draw = () => {
      const now = way();
      for (const e of [...boxes, ...buttons]) e.hidden = now === "none";
      for (const b of buttons) {
        const steps = stepsOf(b);
        if (steps && now !== "steps") steps.hidden = true;
        if (now === "steps") b.setAttribute("aria-expanded", String(steps?.hidden === false));
        else b.removeAttribute("aria-expanded");
      }
    };
    const press = async (button: HTMLElement) => {
      if (way() === "steps") {
        const steps = stepsOf(button);
        if (steps) steps.hidden = !steps.hidden;
      } else if (kept) {
        const asked = kept;
        kept = null;   // (spent, whatever is answered: the button goes until the browser sends another)
        try { await asked.prompt(); } catch { /* the browser would not */ }
      }
      draw();
    };
    win.addEventListener("beforeinstallprompt", (e) => {
      e.preventDefault();   // (no bar of the browser's own over the page: the button is the way)
      kept = e as Asked;
      done = false;
      draw();
    });
    win.addEventListener("appinstalled", () => {
      kept = null;
      done = true;
      draw();
      installed();
    });
    for (const b of buttons) b.addEventListener("click", () => void press(b));
    draw();
  } catch { /* an old browser: the buttons stay hidden */ }
}
