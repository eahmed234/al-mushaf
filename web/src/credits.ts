/** Whose work is in the muṣḥaf, and under what licence: the one list, shown in the Settings tab (`creditsHtml`) and on the page about it
 *  (scripts/landing_html.ts). `text`: the licence's own text as the build publishes it (vite.config.ts `licences`), which the
 *  licences ask to go with every copy. test/credits.test.ts holds every package and font that is published to a line here.
 *  Under the app's list: the privacy page and the address to write to. */
import { WORKS, workUrl } from "./books.ts";
import { esc } from "./a11y.ts";
import { isArabic, named, t } from "./i18n.ts";
import { SITE_PAGES } from "./lang.ts";
import { CONTACT, SITE } from "./name.ts";

interface Said { en: string; ar: string }
export interface Credit {
  name: Said;
  /** What it is here for; a line without one is its name and licence. */
  what?: Said;
  licence?: Said;
  /** The licence's text, a path of the site and of the app. */
  text?: string;
  /** A second text that goes with the same work, with what it is called. */
  also?: { name: Said; text: string };
  url?: string;
  /** What it is of the build: npm packages, files. */
  of?: readonly string[];
  /** In the Android and iOS apps alone. */
  app?: true;
  /** What is ours: the page about it says how it may be used, and lists it with nobody's credit. */
  ours?: true;
  /** The printed books: the list of them follows (src/books.ts `WORKS`), which the page about it has as its bibliography. */
  books?: true;
}
const MIT: Said = { en: "MIT licence", ar: "رخصة MIT" }, OFL: Said = { en: "SIL Open Font Licence 1.1", ar: "رخصة الخطوط المفتوحة SIL OFL 1.1" };
const CC_BY: Said = { en: "CC BY 4.0", ar: "رخصة CC BY 4.0" };
const APACHE: Said = { en: "Apache License 2.0", ar: "رخصة Apache 2.0" };

export const CREDITS: readonly Credit[] = [
  { name: { en: "The readings", ar: "القراءات" }, ours: true, licence: CC_BY, url: "https://github.com/eahmed234/al-mushaf/blob/main/data/LICENSE.md",
    what: { en: "Eisa and Yusuf read them from the books, each ruling with its page. Use them freely, with credit.", ar: "استخرجها عيسى ويوسف من الكتب، وكل حكم مع صفحته. استعملها كما تشاء مع نسبتها إلى أصحابها." } },
  { name: { en: "The books and the two poems", ar: "الكتب والمنظومتان" }, books: true,
    what: { en: "Of the books there are page numbers here and, for a farsh word, the few words in which the book names the reading. The text of the poems is al-Zuʿbī’s edition.", ar: "ليس هنا من الكتب إلا أرقام صفحاتها، وفي كلمات الفرش الألفاظ القليلة التي يسمّي بها الكتاب القراءة. ونص المنظومتين من طبعة الزعبي." } },
  { name: { en: "King Fahd Complex (KFGQPC)", ar: "مجمع الملك فهد (KFGQPC)" }, url: "https://qurancomplex.gov.sa",
    what: { en: "The text of Ḥafṣ that every reading is set from, and the eight printed riwāyāt the readings are checked against.", ar: "نص حفص الذي بُنيت عليه القراءات كلها، والروايات الثماني المطبوعة التي قوبلت بها." } },
  { name: { en: "DigitalKhatt: New Madina and Indo-Pak", ar: "DigitalKhatt: خط المدينة والخط الهندي" }, licence: OFL, text: "/hb-madina.otf.LICENSE.txt", url: "https://github.com/DigitalKhatt/digitalkhatt-js",
    also: { name: { en: "The Indo-Pak font’s notice", ar: "إشعار الخط الهندي" }, text: "/indopak.otf.LICENSE.txt" }, of: ["hb-madina.otf", "indopak.otf"],
    what: { en: "The two fonts of the page, by Amine Anane, Tarteel and the DigitalKhatt contributors.", ar: "خطّا الصفحة، من عمل Amine Anane وترتيل والمساهمين في DigitalKhatt." } },
  { name: { en: "DigitalKhatt: how a line is set", ar: "DigitalKhatt: ضبط السطر" }, licence: MIT, text: "/licenses/digitalkhatt-js.txt", url: "https://github.com/DigitalKhatt/digitalkhatt-js",
    of: ["digitalkhatt-js.txt"],
    what: { en: "The lines of the two 15-line pages and the way they are filled come from its code.", ar: "أسطر صفحتي الخمسة عشر سطرًا وطريقة ملئها مأخوذة من شفرته." } },
  { name: { en: "QUL (Quranic Universal Library), Tarteel", ar: "مكتبة QUL القرآنية، ترتيل" }, licence: CC_BY, text: "/indopak16/CREDIT.txt", url: "https://qul.tarteel.ai/resources/mushaf-layout/indopak-16-lines-layout-taj-company",
    what: { en: "The first draft of the 16-line pages. Changed since to follow Darussalam’s print.", ar: "المسوّدة الأولى لصفحات الستة عشر سطرًا، ثم عُدّلت على طبعة دار السلام." } },
  { name: { en: "HarfBuzz", ar: "HarfBuzz" }, licence: { en: "MIT licences", ar: "رخص MIT" }, text: "/licenses/harfbuzz.txt", url: "https://github.com/harfbuzz/harfbuzzjs",
    of: ["harfbuzzjs", "harfbuzz.txt"],
    what: { en: "It shapes the letters.", ar: "يشكّل الحروف ويصلها." } },
  { name: { en: "Amiri", ar: "الخط الأميري" }, licence: OFL, text: "/amiri.woff2.LICENSE.txt", of: ["amiri.woff2", "amiri-OFL.txt"],
    what: { en: "The sūrahs’ names, the poems and the head of the page.", ar: "أسماء السور والمنظومتان ورأس الصفحة." } },
  { name: { en: "Commissioner", ar: "Commissioner" }, licence: OFL, text: "/commissioner.woff2.LICENSE.txt", of: ["commissioner.woff2", "commissioner-OFL.txt"],
    what: { en: "The Latin letters.", ar: "الحروف اللاتينية." } },
  { name: { en: "Marhey", ar: "خط مرحي" }, licence: OFL, text: "/marhey.woff2.LICENSE.txt", of: ["marhey.woff2", "marhey-OFL.txt"],
    what: { en: "The readers’ names in Arabic.", ar: "أسماء القراء بالعربية." } },
  { name: { en: "Noto Sans Arabic", ar: "Noto Sans Arabic" }, licence: OFL, text: "/noto-sans-arabic.woff2.LICENSE.txt",
    of: ["noto-sans-arabic.woff2", "noto-sans-arabic-bold.woff2", "noto-sans-arabic-OFL.txt"] },
  { name: { en: "Capacitor", ar: "Capacitor" }, licence: MIT, text: "/licenses/capacitor.txt", url: "https://capacitorjs.com", app: true,
    of: ["@capacitor/android", "@capacitor/core", "@capacitor/filesystem", "@capacitor/ios", "@capacitor/share", "capacitor.txt"],
    what: { en: "The shell of the phone app.", ar: "غلاف تطبيق الهاتف." } },
  { name: { en: "AndroidX and Kotlin", ar: "AndroidX و Kotlin" }, licence: APACHE, text: "/licenses/android.txt", url: "https://developer.android.com/jetpack/androidx", app: true,
    of: ["android.txt"],
    what: { en: "Libraries the Android app is built on.", ar: "مكتبات يقوم عليها تطبيق أندرويد." } },
  { name: { en: "The code of Wujūh", ar: "شفرة وجوه" }, ours: true, licence: MIT, text: "/licenses/wujuh.txt", url: "https://github.com/eahmed234/al-mushaf",
    what: { en: "Written by Claude, for Eisa and Yusuf. Take it and build on it.", ar: "من كتابة Claude، لعيسى ويوسف. خذها وابنِ عليها." } },
];

/** A line may not break after a slash: "1412/1992" stays in one piece on a narrow screen. */
export const unbroken = (s: string): string => s.replace(/\//g, "/\u2060");

/** The books in the app's list: a title, its author and its print, one under another. */
const worksHtml = (): string => `<ul class="works">${WORKS.flatMap((g) => g.works).map((w) =>
  `<li><a href="${esc(workUrl(w, isArabic() ? "ar" : "en"))}" target="_blank" rel="noopener">${esc(named(w.title))}</a><span>${esc(named(w.author))}. ${esc(unbroken(named(w.print)))}</span></li>`).join("")}</ul>`;

const PRIVACY: Said = { en: "Privacy", ar: "الخصوصية" }, WRITE: Said = { en: "Write to us:", ar: "للمراسلة:" };
const button = (text: string, label: string) => `<button class="link" data-licence="${esc(text)}" aria-expanded="false">${esc(label)}</button>`;
/** Under the app's list: the privacy page (the site's: the app has no such page of its own) and the address to write to. */
const endHtml = (app: boolean): string => {
  const at = SITE_PAGES[isArabic() ? "ar" : "en"].privacy;
  return `<p class="credits-end"><a href="${esc(app ? SITE + at : at)}" target="_blank" rel="noopener">${esc(named(PRIVACY))}</a>` +
    `<span>${esc(named(WRITE))} <a href="mailto:${esc(CONTACT)}" dir="ltr">${esc(CONTACT)}</a></span></p>`;
};

/** The list in the interface's language; a licence's text is opened under its line (`data-licence`), which works offline and in the
 *  app, where a text file of its own would leave no way back. */
export const creditsHtml = (app: boolean): string => `<ul class="credits">${CREDITS.filter((c) => app || !c.app).map((c) =>
  `<li><b>${esc(named(c.name))}</b>${c.what ? `<span>${esc(named(c.what))}</span>` : ""}` + (c.books ? worksHtml() : "") + (c.licence || c.url ? `<div class="cl">` +
  (c.licence ? (c.text ? button(c.text, named(c.licence)) : `<span>${esc(named(c.licence))}</span>`) : "") +
  (c.url ? `<a href="${esc(c.url)}" target="_blank" rel="noopener">${t("Its site")}</a>` : "") + `</div>` : "") +
  // (a list of its own, so that its text opens under its own line)
  (c.also ? `<ul><li><div class="cl">${button(c.also.text, named(c.also.name))}</div></li></ul>` : "") + `</li>`).join("")}</ul>` + endHtml(app);
