/** The books a page is cited from, as a reader reads their names, by the slug a cite gives them (docs/sources.md's table).
 *  The data keeps the slug ("wafi 98-103"); what is shown is the name ("al-Wāfī 98–103", src/i18n.ts `saidCites`).
 *  `data/counts.yaml` is no book: the catalogues cite it where a way depends on where an āyah ends.
 *
 *  Arabic: al-Ḍabbāʿ names البدور الزاهرة and غيث النفع (dabba 213, 230), data/counts.yaml ʿadd al-āy; the other titles are
 *  those of the books' title pages (dabba 3, muradi 1, ghayth-1 1), shortened. test/books.test.ts holds every slug the published files cite to a name. */
export const BOOKS: Readonly<Record<string, { en: string; ar: string }>> = {
  wafi: { en: "al-Wāfī", ar: "الوافي" },
  idah: { en: "al-Īḍāḥ", ar: "الإيضاح" },
  budur: { en: "al-Budūr al-Zāhirah", ar: "البدور الزاهرة" },
  dabba: { en: "al-Ḍabbāʿ, Sharḥ Itḥāf al-Bariyyah", ar: "شرح إتحاف البرية للضباع" },
  muradi: { en: "al-Murādī on Ḥamzah’s and Hishām’s stop on hamzah", ar: "المرادي: شرح باب وقف حمزة وهشام على الهمز" },
  "ghayth-1": { en: "Ghayth al-Nafʿ, part 1", ar: "غيث النفع، ١" },
  "ghayth-2": { en: "al-Ḍabbāʿ, Mukhtaṣar Bulūgh al-Umniyyah", ar: "مختصر بلوغ الأمنية للضباع" },
  rawd: { en: "al-Rawḍ al-Naḍīr", ar: "الروض النضير" },
  ahsan: { en: "Aḥsan al-Bayān (Ḍamrah)", ar: "أحسن البيان لضمرة" },
  ithaf: { en: "Itḥāf al-Nufūs al-Ṭayyibah (al-ʿĀzimī)", ar: "إتحاف النفوس الطيبة للعازمي" },
  "data/counts.yaml": { en: "the āyah counts", ar: "عدّ الآي" },
};

interface Said { en: string; ar: string }
/** A printed book the readings are taken from, as a bibliography gives it. */
export interface Work {
  /** Its slugs in tools/books.tsv: one work may be cited from two printings. */
  slugs: readonly string[];
  title: Said;
  author: Said;
  /** Editor, edition, publisher, place and year, as far as the title page and its back have them. */
  print: Said;
  /** The book at Aljam3, where the copy that was read is kept (tools/books.tsv `aljam3_book`). */
  aljam3: number;
}
export interface WorkGroup { for: Said; works: readonly Work[] }

/** The books of the twenty by what they are read for (docs/sources.md, "What each is for"); those of the readings beside them are not
 *  listed while these are an experiment (docs/decisions.md, Scope). Every line is from the book's own first pages (read 2026-12-28):
 *  wafi 1-2, idah 1-2, budur 1, dabba 1-2, ghayth-1 1-2, muradi 1-2, faraid 1-2, murshid 1-2, durrah 1-2; shatibiyyah 97, 103 (its
 *  copy has no title page); bayan 1-2 (no imprint in the copy). The year of muradi is under a stamp, and only the Hijrī one can be read. */
export const WORKS: readonly WorkGroup[] = [
  { for: { en: "The seven readers", ar: "القراء السبعة" }, works: [
    { slugs: ["wafi"], aljam3: 1037, title: { en: "al-Wāfī fī sharḥ al-Shāṭibiyyah", ar: "الوافي في شرح الشاطبية" }, author: { en: "ʿAbd al-Fattāḥ al-Qāḍī", ar: "عبد الفتاح القاضي" },
      print: { en: "4th ed. Jeddah: Maktabat al-Sawādī, 1412/1992", ar: "ط ٤، مكتبة السوادي، جدة، ١٤١٢هـ/١٩٩٢م" } },
    { slugs: ["dabba", "ghayth-2"], aljam3: 16390, title: { en: "Sharḥ Itḥāf al-Bariyyah (Mukhtaṣar Bulūgh al-Umniyyah)", ar: "شرح إتحاف البرية (مختصر بلوغ الأمنية)" }, author: { en: "ʿAlī Muḥammad al-Ḍabbāʿ", ar: "علي محمد الضباع" },
      print: { en: "Ed. ʿUmar ibn Mālam Abah. 1st ed. Riyadh: Aḍwāʾ al-Salaf, 1428/2007", ar: "تحقيق عمر بن مالم أبه، ط ١، أضواء السلف، الرياض، ١٤٢٨هـ/٢٠٠٧م" } },
    { slugs: ["ghayth-1"], aljam3: 1045, title: { en: "Ghayth al-Nafʿ fī al-qirāʾāt al-sabʿ", ar: "غيث النفع في القراءات السبع" }, author: { en: "ʿAlī al-Nūrī al-Ṣafāqusī", ar: "علي النوري الصفاقسي" },
      print: { en: "Ed. Muḥammad ʿAbd al-Qādir Shāhīn. 1st ed. Beirut: Dār al-Kutub al-ʿIlmiyyah, 1419/1999", ar: "ضبط محمد عبد القادر شاهين، ط ١، دار الكتب العلمية، بيروت، ١٤١٩هـ/١٩٩٩م" } },
    { slugs: ["muradi"], aljam3: 16328, title: { en: "Sharḥ bāb waqf Ḥamzah wa-Hishām ʿalā al-hamz", ar: "شرح باب وقف حمزة وهشام على الهمز" }, author: { en: "Ḥasan ibn Qāsim al-Murādī", ar: "حسن بن قاسم المرادي" },
      print: { en: "Ed. Muḥammad Khuḍayr al-Zawbaʿī. Dār al-Manāhij, 1432 AH", ar: "تحقيق محمد خضير الزوبعي، دار المناهج، ١٤٣٢هـ" } },
  ] },
  { for: { en: "The three after them", ar: "الثلاثة بعدهم" }, works: [
    { slugs: ["idah"], aljam3: 16501, title: { en: "al-Īḍāḥ li-matn al-Durrah", ar: "الإيضاح لمتن الدرة" }, author: { en: "ʿAbd al-Fattāḥ al-Qāḍī", ar: "عبد الفتاح القاضي" },
      print: { en: "Ed. ʿAbd al-Qayyūm al-Sindī. 1st ed. Makkah: Maktabat al-Asadī, 1429/2008", ar: "تصحيح عبد القيوم السندي، ط ١، مكتبة الأسدي، مكة المكرمة، ١٤٢٩هـ/٢٠٠٨م" } },
  ] },
  { for: { en: "All ten, where a word was in question", ar: "العشرة، حيث احتاجت كلمة إلى نظر" }, works: [
    { slugs: ["budur"], aljam3: 3480, title: { en: "al-Budūr al-Zāhirah fī al-qirāʾāt al-ʿashr", ar: "البدور الزاهرة في القراءات العشر" }, author: { en: "ʿAbd al-Fattāḥ al-Qāḍī", ar: "عبد الفتاح القاضي" },
      print: { en: "Beirut: Dār al-Kitāb al-ʿArabī, no date", ar: "دار الكتاب العربي، بيروت، بلا تاريخ" } },
  ] },
  { for: { en: "Where each āyah ends", ar: "عدّ الآي" }, works: [
    { slugs: ["faraid"], aljam3: 3509, title: { en: "al-Farāʾid al-Ḥisān, with its commentary Nafāʾis al-Bayān", ar: "الفرائد الحسان ومعه نفائس البيان" }, author: { en: "ʿAbd al-Fattāḥ al-Qāḍī", ar: "عبد الفتاح القاضي" },
      print: { en: "1st ed. Madinah: Maktabat al-Dār, 1404 AH", ar: "ط ١، مكتبة الدار، المدينة المنورة، ١٤٠٤هـ" } },
    { slugs: ["bayan"], aljam3: 3482, title: { en: "al-Bayān fī ʿadd āy al-Qurʾān", ar: "البيان في عدّ آي القرآن" }, author: { en: "Abū ʿAmr al-Dānī", ar: "أبو عمرو الداني" },
      print: { en: "Ed. Ghānim Qaddūrī al-Ḥamad", ar: "تحقيق غانم قدوري الحمد" } },
    { slugs: ["murshid"], aljam3: 4752, title: { en: "Murshid al-Khillān ilā maʿrifat ʿadd āy al-Qurʾān", ar: "مرشد الخلان إلى معرفة عدّ آي القرآن" }, author: { en: "ʿAbd al-Rāziq ʿAlī Ibrāhīm Mūsā", ar: "عبد الرازق علي إبراهيم موسى" },
      print: { en: "1st ed. Beirut: al-Maktabah al-ʿAṣriyyah, 1409/1989", ar: "ط ١، المكتبة العصرية، بيروت، ١٤٠٩هـ/١٩٨٩م" } },
  ] },
  { for: { en: "The two poems, whose verses the rulings show", ar: "المنظومتان، ومنهما شواهد الأحكام" }, works: [
    { slugs: ["shatibiyyah"], aljam3: 16007, title: { en: "Ḥirz al-Amānī wa-wajh al-tahānī (al-Shāṭibiyyah)", ar: "حرز الأماني ووجه التهاني (الشاطبية)" }, author: { en: "al-Qāsim ibn Fīrruh al-Shāṭibī", ar: "القاسم بن فيره الشاطبي" },
      print: { en: "Ed. Muḥammad Tamīm al-Zuʿbī. Madinah: Maktabat Dār al-Hudā", ar: "ضبط محمد تميم الزعبي، مكتبة دار الهدى، المدينة المنورة" } },
    { slugs: ["durrah"], aljam3: 15857, title: { en: "al-Durrah al-Muḍiyyah", ar: "الدرة المضية" }, author: { en: "Ibn al-Jazarī", ar: "ابن الجزري" },
      print: { en: "Ed. Muḥammad Tamīm al-Zuʿbī. Maktabat Dār al-Hudā, 1414/1994", ar: "ضبط محمد تميم الزعبي، مكتبة دار الهدى، ١٤١٤هـ/١٩٩٤م" } },
  ] },
];
/** The book's page at Aljam3, in the reader's language. */
export const workUrl = (w: Work, lang: "en" | "ar"): string => `https://aljam3.com/${lang}/${w.aljam3}`;
