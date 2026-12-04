export type Locale = "en" | "ar";

export type Direction = "ltr" | "rtl";

type Dictionary = Record<string, string>;

const en: Dictionary = {
  appName: "AI Presentation Studio",
  tagline: "Design, generate and review multi-day training decks.",
  phase: "Phase 0 · Foundation",
  language: "Language",
  english: "English",
  arabic: "العربية",
  backendStatus: "Backend",
  statusReady: "Connected",
  statusDegraded: "Degraded",
  statusOffline: "Offline",
  checking: "Checking…",
  retry: "Retry",
  projects: "Training projects",
  projectsHint: "Projects created locally on this computer.",
  newProject: "New project",
  title: "Title",
  titlePlaceholder: "e.g. Cybersecurity Fundamentals",
  description: "Description",
  descriptionPlaceholder: "Scope, prerequisites and expected outcomes",
  targetAudience: "Target audience",
  targetAudiencePlaceholder: "e.g. IT operations staff",
  durationDays: "Training days",
  create: "Create project",
  creating: "Creating…",
  empty: "No projects yet. Create your first training project.",
  delete: "Delete",
  daySingular: "day",
  dayPlural: "days",
  totalProjects: "Total",
  loading: "Loading…",
  version: "Version",
  schema: "Schema",
  titleRequired: "Enter a project title.",
  formError: "The project could not be created.",
  loadError: "The project list could not be loaded.",
  offlineHint:
    "The local backend is not responding. Restart the application or check the log file.",
  arabicSample: "Sample: دورة تدريبية لمدة خمسة أيام",
};

const ar: Dictionary = {
  appName: "استوديو العروض التقديمية بالذكاء الاصطناعي",
  tagline: "تصميم وإنشاء ومراجعة عروض تدريبية متعددة الأيام.",
  phase: "المرحلة ٠ · الأساس",
  language: "اللغة",
  english: "English",
  arabic: "العربية",
  backendStatus: "الخدمة المحلية",
  statusReady: "متصل",
  statusDegraded: "تدهور",
  statusOffline: "غير متصل",
  checking: "جارٍ التحقق…",
  retry: "إعادة المحاولة",
  projects: "المشاريع التدريبية",
  projectsHint: "المشاريع محفوظة محلياً على هذا الجهاز.",
  newProject: "مشروع جديد",
  title: "العنوان",
  titlePlaceholder: "مثال: أساسيات الأمن السيبراني",
  description: "الوصف",
  descriptionPlaceholder: "النطاق والمتطلبات المسبقة والنتائج المتوقعة",
  targetAudience: "الجمهور المستهدف",
  targetAudiencePlaceholder: "مثال: موظفو تقنية المعلومات",
  durationDays: "أيام التدريب",
  create: "إنشاء المشروع",
  creating: "جارٍ الإنشاء…",
  empty: "لا توجد مشاريع بعد. أنشئ أول مشروع تدريبي.",
  delete: "حذف",
  daySingular: "يوم",
  dayPlural: "أيام",
  totalProjects: "الإجمالي",
  loading: "جارٍ التحميل…",
  version: "الإصدار",
  schema: "المخطط",
  titleRequired: "أدخل عنوان المشروع.",
  formError: "تعذر إنشاء المشروع.",
  loadError: "تعذر تحميل قائمة المشاريع.",
  offlineHint: "الخدمة المحلية لا تستجيب. أعد تشغيل التطبيق أو راجع ملف السجل.",
  arabicSample: "نموذج: دورة تدريبية لمدة خمسة أيام",
};

export const dictionaries: Record<Locale, Dictionary> = { en, ar };

export const localeDirection: Record<Locale, Direction> = { en: "ltr", ar: "rtl" };

export const supportedLocales: Locale[] = ["en", "ar"];

export function translate(locale: Locale, key: string): string {
  return dictionaries[locale][key] ?? dictionaries.en[key] ?? key;
}

export function directionFor(locale: Locale): Direction {
  return localeDirection[locale];
}

export function isLocale(value: string): value is Locale {
  return (supportedLocales as string[]).includes(value);
}
