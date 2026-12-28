/** The books a page is cited from, as a reader reads their names, by the slug a cite gives them (docs/sources.md's table).
 *  The data keeps the slug ("wafi 98-103"); what is shown is the name ("al-Wāfī 98–103", src/i18n.ts `saidCites`).
 *  `data/counts.yaml` is no book: the catalogues cite it where a way depends on where an āyah ends.
 *
 *  Arabic: data/tahrir/dabba.yaml names البدور الزاهرة and غيث النفع, data/counts.yaml ʿadd al-āy; the other titles are
 *  those of the books' title pages (dabba 3, muradi 1, ghayth-1 1), shortened. test/books.test.ts holds every slug the published files cite to a name. */
export const BOOKS: Readonly<Record<string, { en: string; ar: string }>> = {
  wafi: { en: "al-Wāfī", ar: "الوافي" },
  idah: { en: "al-Īḍāḥ", ar: "الإيضاح" },
  budur: { en: "al-Budūr al-Zāhirah", ar: "البدور الزاهرة" },
  dabba: { en: "al-Ḍabbāʿ, Sharḥ Itḥāf al-Bariyyah", ar: "شرح إتحاف البرية للضباع" },
  muradi: { en: "al-Murādī on Ḥamzah's and Hishām's stop on hamzah", ar: "المرادي: شرح باب وقف حمزة وهشام على الهمز" },
  "ghayth-1": { en: "Ghayth al-Nafʿ, part 1", ar: "غيث النفع، ١" },
  "ghayth-2": { en: "al-Ḍabbāʿ, Mukhtaṣar Bulūgh al-Umniyyah", ar: "مختصر بلوغ الأمنية للضباع" },
  rawd: { en: "al-Rawḍ al-Naḍīr", ar: "الروض النضير" },
  ahsan: { en: "Aḥsan al-Bayān (Ḍamrah)", ar: "أحسن البيان لضمرة" },
  ithaf: { en: "Itḥāf al-Nufūs al-Ṭayyibah (al-ʿĀzimī)", ar: "إتحاف النفوس الطيبة للعازمي" },
  "data/counts.yaml": { en: "the āyah counts", ar: "عدّ الآي" },
};
