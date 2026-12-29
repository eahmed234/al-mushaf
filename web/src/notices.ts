/** What the reader is told where a page layout, a script or its signs are not the ones asked for (src/edition.ts, which the checks of
 *  every page import, says nothing itself). */
import type { Layout } from "./edition.ts";
import { t } from "./i18n.ts";

/** The line said where the layout asked for is not the one shown. */
export const layoutNotice = (missing: string, shown: Layout): string =>
  missing === "madinah15" ? t("The 15-line page is not available here. Showing {0} lines.", shown.rows)
    : missing === "indopak13" ? t("The 13-line page is not available here. Showing {0} lines.", shown.rows)
    : missing === "indopak15" ? t("The 15-line Indo-Pak page is not available here. Showing {0} lines.", shown.rows)
    : missing === "indopak16" ? t("The 16-line page is not available here. Showing {0} lines.", shown.rows)
      : t("That page layout is not available here. Showing {0} lines.", shown.rows);
export const scriptNotice = () => t("The Indo-Pak script could not be loaded. Showing Madinah.");
export const pausesNotice = () => t("The Indo-Pak pause signs could not be loaded. Showing Madinah.");
export const printSignsNotice = () => t("The 16-line print’s pause signs could not be loaded. Showing the text’s own.");
