/** Whose work is in the muṣḥaf, and under what licence: the one list, shown in the Settings tab (`creditsHtml`) and on the page about it
 *  (scripts/landing_html.ts). `text`: the licence's own text as the build publishes it (vite.config.ts `licences`), which the
 *  licences ask to go with every copy. test/credits.test.ts holds every package and font that is published to a line here. */
import { BOOKS } from "./books.ts";
import { esc } from "./a11y.ts";
import { named, t } from "./i18n.ts";

interface Said { en: string; ar: string }
export interface Credit {
  name: Said;
  what: Said;
  licence?: Said;
  /** The licence's text, a path of the site and of the app. */
  text?: string;
  url?: string;
  /** What it is of the build: npm packages, files. */
  of?: readonly string[];
  /** In the Android and iOS apps alone. */
  app?: true;
}
const MIT: Said = { en: "MIT licence", ar: "رخصة MIT" }, OFL: Said = { en: "SIL Open Font Licence 1.1", ar: "رخصة الخطوط المفتوحة SIL OFL 1.1" };
const CC_BY: Said = { en: "CC BY 4.0", ar: "رخصة CC BY 4.0" };
const books = (lang: "en" | "ar") => Object.entries(BOOKS).filter(([slug]) => !slug.includes("/")).map(([, b]) => b[lang]).join(lang === "ar" ? "، و" : "; ");

export const CREDITS: readonly Credit[] = [
  { name: { en: "The readings", ar: "القراءات" }, licence: CC_BY, url: "https://github.com/eahmed234/al-mushaf/blob/main/data/LICENSE.md",
    what: { en: "Eisa and Yusuf read them from the books, each ruling with its page. Use them freely, with credit.", ar: "استخرجها عيسى ويوسف من الكتب، وكل حكم مع صفحته. استعملها كما تشاء مع نسبتها إلى أصحابها." } },
  { name: { en: "The books", ar: "الكتب" },
    what: { en: `${books("en")}. Only their page numbers are here.`, ar: `${books("ar")}. وليس هنا منها إلا أرقام صفحاتها.` } },
  { name: { en: "The two poems", ar: "المنظومتان" },
    what: { en: "al-Shāṭibiyyah and the Durrah, in the text of al-Zuʿbī's edition.", ar: "الشاطبية والدرة، بنص طبعة الزعبي." } },
  { name: { en: "King Fahd Complex (KFGQPC)", ar: "مجمع الملك فهد (KFGQPC)" }, url: "https://qurancomplex.gov.sa",
    what: { en: "The text of Ḥafṣ that every reading is set from, and the eight printed riwāyāt the readings are checked against.", ar: "نص حفص الذي بُنيت عليه القراءات كلها، والروايات الثماني المطبوعة التي قوبلت بها." } },
  { name: { en: "DigitalKhatt: New Madina and IndoPak", ar: "DigitalKhatt: خط المدينة والخط الهندي" }, licence: OFL, text: "/hb-madina.otf.LICENSE.txt", url: "https://github.com/DigitalKhatt/digitalkhatt-js",
    of: ["hb-madina.otf", "indopak.otf"],
    what: { en: "The two fonts of the page, by Amine Anane, Tarteel and the DigitalKhatt contributors.", ar: "خطّا الصفحة، من عمل Amine Anane وترتيل والمساهمين في DigitalKhatt." } },
  { name: { en: "DigitalKhatt: how a line is set", ar: "DigitalKhatt: ضبط السطر" }, licence: MIT, text: "/licenses/digitalkhatt-js.txt", url: "https://github.com/DigitalKhatt/digitalkhatt-js",
    of: ["digitalkhatt-js.txt"],
    what: { en: "The lines of the 15-line page and the way they are filled come from its code.", ar: "أسطر صفحة الخمسة عشر سطرًا وطريقة ملئها مأخوذة من شفرته." } },
  { name: { en: "QUL (Quranic Universal Library), Tarteel", ar: "مكتبة QUL القرآنية، ترتيل" }, licence: CC_BY, text: "/indopak16/CREDIT.txt", url: "https://qul.tarteel.ai/resources/mushaf-layout/indopak-16-lines-layout-taj-company",
    what: { en: "The first draft of the 16-line pages. Changed since to follow Darussalam's print.", ar: "المسوّدة الأولى لصفحات الستة عشر سطرًا، ثم عُدّلت على طبعة دار السلام." } },
  { name: { en: "HarfBuzz", ar: "HarfBuzz" }, licence: { en: "MIT licences", ar: "رخص MIT" }, text: "/licenses/harfbuzz.txt", url: "https://github.com/harfbuzz/harfbuzzjs",
    of: ["harfbuzzjs", "harfbuzz.txt"],
    what: { en: "It shapes the letters.", ar: "يشكّل الحروف ويصلها." } },
  { name: { en: "Amiri", ar: "الخط الأميري" }, licence: OFL, text: "/amiri.woff2.LICENSE.txt", of: ["amiri.woff2", "amiri-OFL.txt"],
    what: { en: "The sūrahs' names, the poems and the head of the page.", ar: "أسماء السور والمنظومتان ورأس الصفحة." } },
  { name: { en: "Commissioner", ar: "Commissioner" }, licence: OFL, text: "/commissioner.woff2.LICENSE.txt", of: ["commissioner.woff2", "commissioner-OFL.txt"],
    what: { en: "The Latin letters.", ar: "الحروف اللاتينية." } },
  { name: { en: "Marhey", ar: "خط مرحي" }, licence: OFL, text: "/marhey.woff2.LICENSE.txt", of: ["marhey.woff2", "marhey-OFL.txt"],
    what: { en: "The readers' names in Arabic.", ar: "أسماء القراء بالعربية." } },
  { name: { en: "Capacitor", ar: "Capacitor" }, licence: MIT, text: "/licenses/capacitor.txt", url: "https://capacitorjs.com", app: true,
    of: ["@capacitor/android", "@capacitor/core", "@capacitor/filesystem", "@capacitor/ios", "@capacitor/share", "capacitor.txt"],
    what: { en: "The shell of the phone app.", ar: "غلاف تطبيق الهاتف." } },
  { name: { en: "The code of Wujūh", ar: "شفرة وجوه" }, licence: MIT, text: "/licenses/wujuh.txt", url: "https://github.com/eahmed234/al-mushaf",
    what: { en: "By Eisa and Yusuf. Take it and build on it.", ar: "من عمل عيسى ويوسف. خذها وابنِ عليها." } },
];

/** The list in the interface's language; a licence's text is opened under its line (`data-licence`), which works offline and in the
 *  app, where a text file of its own would leave no way back. */
export const creditsHtml = (app: boolean): string => `<ul class="credits">${CREDITS.filter((c) => app || !c.app).map((c) =>
  `<li><b>${esc(named(c.name))}</b><span>${esc(named(c.what))}</span>` + (c.licence || c.url ? `<div class="cl">` +
  (c.licence ? (c.text ? `<button class="link" data-licence="${esc(c.text)}" aria-expanded="false">${esc(named(c.licence))}</button>` : `<span>${esc(named(c.licence))}</span>`) : "") +
  (c.url ? `<a href="${esc(c.url)}" target="_blank" rel="noopener">${t("Its site")}</a>` : "") + `</div>` : "") + `</li>`).join("")}</ul>`;
