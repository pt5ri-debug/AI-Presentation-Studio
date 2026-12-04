export type Locale = "en" | "ar";

export type Direction = "ltr" | "rtl";

type Dictionary = Record<string, string>;

const en: Dictionary = {
  appName: "AI Presentation Studio",
  tagline: "Author multi-day training decks with AI assistance.",

  navDashboard: "Dashboard",
  navProjects: "Projects",
  navSettings: "Settings",
  navigation: "Navigation",

  cancel: "Cancel",
  save: "Save",
  saveChanges: "Save changes",
  create: "Create project",
  creating: "Creating…",
  saving: "Saving…",
  close: "Close",
  delete: "Delete",
  edit: "Edit",
  duplicate: "Duplicate",
  rename: "Rename",
  open: "Open",
  retry: "Retry",
  loading: "Loading…",
  search: "Search",
  refresh: "Refresh",
  confirm: "Confirm",
  dismiss: "Dismiss",
  language: "Language",
  theme: "Theme",

  backendLabel: "Backend",
  statusChecking: "Checking…",
  statusReady: "Connected",
  statusDegraded: "Degraded",
  statusOffline: "Offline",
  versionLabel: "Version",

  dashboardTitle: "Dashboard",
  dashboardSubtitle: "Your training projects at a glance.",
  statProjects: "Projects",
  statDays: "Training days",
  statLastOpened: "Last opened",
  recentProjects: "Recent projects",
  recentEmpty: "Projects you open will appear here.",
  viewAll: "View all projects",
  getStartedTitle: "Start your first training project",
  getStartedBody:
    "Create a project, describe the subject and audience, then let the studio plan the days, content and slides.",
  createFirstProject: "Create your first project",

  projectsTitle: "Projects",
  projectsSubtitle: "Create, edit, duplicate and organise your local projects.",
  newProject: "New project",
  searchPlaceholder: "Search by name, subject or description",
  sortLabel: "Sort by",
  sortUpdated: "Last modified",
  sortCreated: "Newest",
  sortName: "Name",
  sortRecent: "Recently opened",
  emptyTitle: "No projects yet",
  emptyBody: "Create a project to start planning your training.",
  noResultsTitle: "No matching projects",
  noResultsBody: "Try a different search term.",
  clearSearch: "Clear search",
  loadMore: "Load more",
  showingCount: "Showing {shown} of {total}",

  formCreateTitle: "New training project",
  formEditTitle: "Edit project",
  formRenameTitle: "Rename project",
  fieldName: "Project name",
  fieldNamePlaceholder: "e.g. Cybersecurity Fundamentals",
  fieldDescription: "Description",
  fieldDescriptionPlaceholder: "Scope, prerequisites and expected outcomes",
  fieldSubject: "Main subject",
  fieldSubjectPlaceholder: "e.g. Network security",
  fieldPresentationLanguage: "Presentation language",
  fieldInterfaceLanguage: "Interface language",
  fieldAudience: "Target audience",
  fieldAudiencePlaceholder: "e.g. IT operations staff",
  fieldLevel: "Training level",
  fieldDays: "Training days",
  fieldLocation: "Project location",
  fieldLocationPlaceholder: "Leave empty to use the application data folder",
  browse: "Browse…",
  levelBeginner: "Beginner",
  levelIntermediate: "Intermediate",
  levelAdvanced: "Advanced",
  levelExpert: "Expert",
  langEnglish: "English",
  langArabic: "Arabic",
  langMixed: "Arabic and English",
  nameRequired: "Enter a project name.",
  nameTooLong: "Keep the name under 200 characters.",
  daysRange: "Training days must be between 1 and 60.",
  renameHint: "Only the project name changes.",

  daysCount: "{count} days",
  oneDay: "1 day",
  levelLabel: "Level",
  updatedLabel: "Updated",
  createdLabel: "Created",
  openedLabel: "Last opened",
  neverOpened: "Not opened yet",
  subjectLabel: "Subject",
  audienceLabel: "Audience",
  locationLabel: "Location",
  idLabel: "Project ID",
  notSet: "Not set",
  projectDetails: "Project details",

  deleteTitle: "Delete project",
  deleteBody: "“{name}” and all of its local data will be deleted. This cannot be undone.",
  deleteConfirm: "Delete project",
  createdSuccess: "Project created.",
  updatedSuccess: "Project saved.",
  deletedSuccess: "Project deleted.",
  renamedSuccess: "Project renamed.",
  duplicatedSuccess: "Project duplicated.",
  openedSuccess: "Project opened.",

  settingsTitle: "Settings",
  settingsSubtitle: "Appearance, language and local storage.",
  appearanceSection: "Appearance",
  themeLight: "Light",
  themeDark: "Dark",
  themeSystem: "System",
  languageSection: "Language",
  interfaceLanguage: "Interface language",
  interfaceLanguageHint: "Changes the interface immediately. Project content is unaffected.",
  dataSection: "Local data",
  dataDirLabel: "Data folder",
  dataDirHint:
    "Projects, logs and the database stay on this computer, under your user profile. Nothing is uploaded.",
  aboutSection: "About",
  aboutBody: "AI Presentation Studio · Phase 1 desktop application.",
  backendSection: "Local backend",
  backendUrlLabel: "Address",
  platformLabel: "Platform",
  schemaLabel: "Database schema",

  offlineTitle: "The local backend is not responding",
  offlineBody: "Restart the application or check the log file in the data folder.",
  loadFailed: "The project list could not be loaded.",
  saveFailed: "The project could not be saved.",
  deleteFailed: "The project could not be deleted.",
  duplicateFailed: "The project could not be duplicated.",
  openFailed: "The project could not be opened.",
  validationFailed: "Check the highlighted fields.",
  networkError: "The local backend is unreachable.",

  closeDialog: "Close dialog",
  projectActions: "Project actions",
  searchProjects: "Search projects",
};

const ar: Dictionary = {
  appName: "استوديو العروض التقديمية بالذكاء الاصطناعي",
  tagline: "أنشئ عروضاً تدريبية متعددة الأيام بمساعدة الذكاء الاصطناعي.",

  navDashboard: "لوحة المعلومات",
  navProjects: "المشاريع",
  navSettings: "الإعدادات",
  navigation: "التنقل",

  cancel: "إلغاء",
  save: "حفظ",
  saveChanges: "حفظ التغييرات",
  create: "إنشاء مشروع",
  creating: "جارٍ الإنشاء…",
  saving: "جارٍ الحفظ…",
  close: "إغلاق",
  delete: "حذف",
  edit: "تعديل",
  duplicate: "تكرار",
  rename: "إعادة تسمية",
  open: "فتح",
  retry: "إعادة المحاولة",
  loading: "جارٍ التحميل…",
  search: "بحث",
  refresh: "تحديث",
  confirm: "تأكيد",
  dismiss: "تجاهل",
  language: "اللغة",
  theme: "نمط الألوان",

  backendLabel: "الخدمة المحلية",
  statusChecking: "جارٍ التحقق…",
  statusReady: "متصل",
  statusDegraded: "تدهور",
  statusOffline: "غير متصل",
  versionLabel: "الإصدار",

  dashboardTitle: "لوحة المعلومات",
  dashboardSubtitle: "نظرة سريعة على مشاريعك التدريبية.",
  statProjects: "المشاريع",
  statDays: "أيام التدريب",
  statLastOpened: "آخر فتح",
  recentProjects: "المشاريع الأخيرة",
  recentEmpty: "ستظهر هنا المشاريع التي تفتحها.",
  viewAll: "عرض كل المشاريع",
  getStartedTitle: "ابدأ أول مشروع تدريبي",
  getStartedBody:
    "أنشئ مشروعاً وحدد الموضوع والجمهور، ثم يدع الاستوديو يخطط الأيام والمحتوى والشرائح.",
  createFirstProject: "أنشئ مشروعك الأول",

  projectsTitle: "المشاريع",
  projectsSubtitle: "أنشئ المشاريع وعدّلها وكرّرها ونظّمها محلياً.",
  newProject: "مشروع جديد",
  searchPlaceholder: "ابحث بالاسم أو الموضوع أو الوصف",
  sortLabel: "ترتيب حسب",
  sortUpdated: "آخر تعديل",
  sortCreated: "الأحدث",
  sortName: "الاسم",
  sortRecent: "آخر فتح",
  emptyTitle: "لا توجد مشاريع بعد",
  emptyBody: "أنشئ مشروعاً لبدء التخطيط للتدريب.",
  noResultsTitle: "لا توجد نتائج مطابقة",
  noResultsBody: "جرّب كلمة بحث أخرى.",
  clearSearch: "مسح البحث",
  loadMore: "تحميل المزيد",
  showingCount: "عرض {shown} من {total}",

  formCreateTitle: "مشروع تدريبي جديد",
  formEditTitle: "تعديل المشروع",
  formRenameTitle: "إعادة تسمية المشروع",
  fieldName: "اسم المشروع",
  fieldNamePlaceholder: "مثال: أساسيات الأمن السيبراني",
  fieldDescription: "الوصف",
  fieldDescriptionPlaceholder: "النطاق والمتطلبات المسبقة والنتائج المتوقعة",
  fieldSubject: "الموضوع الرئيسي",
  fieldSubjectPlaceholder: "مثال: أمن الشبكات",
  fieldPresentationLanguage: "لغة العرض",
  fieldInterfaceLanguage: "لغة الواجهة",
  fieldAudience: "الجمهور المستهدف",
  fieldAudiencePlaceholder: "مثال: موظفو تقنية المعلومات",
  fieldLevel: "المستوى التدريبي",
  fieldDays: "أيام التدريب",
  fieldLocation: "موقع المشروع",
  fieldLocationPlaceholder: "اتركه فارغاً لاستخدام مجلد بيانات التطبيق",
  browse: "استعراض…",
  levelBeginner: "مبتدئ",
  levelIntermediate: "متوسط",
  levelAdvanced: "متقدم",
  levelExpert: "خبير",
  langEnglish: "الإنجليزية",
  langArabic: "العربية",
  langMixed: "العربية والإنجليزية",
  nameRequired: "أدخل اسم المشروع.",
  nameTooLong: "اجعل الاسم أقل من ٢٠٠ حرف.",
  daysRange: "يجب أن تكون أيام التدريب بين ١ و٦٠.",
  renameHint: "يتغير اسم المشروع فقط.",

  daysCount: "{count} أيام",
  oneDay: "يوم واحد",
  levelLabel: "المستوى",
  updatedLabel: "آخر تحديث",
  createdLabel: "تاريخ الإنشاء",
  openedLabel: "آخر فتح",
  neverOpened: "لم يُفتح بعد",
  subjectLabel: "الموضوع",
  audienceLabel: "الجمهور",
  locationLabel: "الموقع",
  idLabel: "معرّف المشروع",
  notSet: "غير محدد",
  projectDetails: "تفاصيل المشروع",

  deleteTitle: "حذف المشروع",
  deleteBody: "سيُحذف «{name}» وكل بياناته المحلية. لا يمكن التراجع عن هذا الإجراء.",
  deleteConfirm: "حذف المشروع",
  createdSuccess: "تم إنشاء المشروع.",
  updatedSuccess: "تم حفظ المشروع.",
  deletedSuccess: "تم حذف المشروع.",
  renamedSuccess: "تمت إعادة تسمية المشروع.",
  duplicatedSuccess: "تم تكرار المشروع.",
  openedSuccess: "تم فتح المشروع.",

  settingsTitle: "الإعدادات",
  settingsSubtitle: "المظهر واللغة والتخزين المحلي.",
  appearanceSection: "المظهر",
  themeLight: "فاتح",
  themeDark: "داكن",
  themeSystem: "النظام",
  languageSection: "اللغة",
  interfaceLanguage: "لغة الواجهة",
  interfaceLanguageHint: "تتغير الواجهة فوراً. لا يؤثر ذلك على محتوى المشروع.",
  dataSection: "البيانات المحلية",
  dataDirLabel: "مجلد البيانات",
  dataDirHint: "تبقى المشاريع والسجلات وقاعدة البيانات على هذا الجهاز. لا يُرفع أي شيء.",
  aboutSection: "حول التطبيق",
  aboutBody: "استوديو العروض التقديمية بالذكاء الاصطناعي · تطبيق سطح المكتب للمرحلة ١.",
  backendSection: "الخدمة المحلية",
  backendUrlLabel: "العنوان",
  platformLabel: "المنصة",
  schemaLabel: "مخطط قاعدة البيانات",

  offlineTitle: "الخدمة المحلية لا تستجيب",
  offlineBody: "أعد تشغيل التطبيق أو راجع ملف السجل في مجلد البيانات.",
  loadFailed: "تعذر تحميل قائمة المشاريع.",
  saveFailed: "تعذر حفظ المشروع.",
  deleteFailed: "تعذر حذف المشروع.",
  duplicateFailed: "تعذر تكرار المشروع.",
  openFailed: "تعذر فتح المشروع.",
  validationFailed: "راجع الحقول المحددة.",
  networkError: "تعذر الوصول إلى الخدمة المحلية.",

  closeDialog: "إغلاق النافذة",
  projectActions: "إجراءات المشروع",
  searchProjects: "البحث في المشاريع",
};

export const dictionaries: Record<Locale, Dictionary> = { en, ar };

export const localeDirection: Record<Locale, Direction> = { en: "ltr", ar: "rtl" };

export const supportedLocales: Locale[] = ["en", "ar"];

export function translate(
  locale: Locale,
  key: string,
  values?: Record<string, string | number>,
): string {
  const template = dictionaries[locale][key] ?? dictionaries.en[key] ?? key;
  if (!values) {
    return template;
  }
  return template.replace(/\{(\w+)\}/g, (match, name: string) =>
    name in values ? String(values[name]) : match,
  );
}

export function directionFor(locale: Locale): Direction {
  return localeDirection[locale];
}

export function isLocale(value: string): value is Locale {
  return (supportedLocales as string[]).includes(value);
}

export function formatDate(locale: Locale, value: string | null | undefined): string {
  if (!value) {
    return "";
  }
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return "";
  }
  return new Intl.DateTimeFormat(locale === "ar" ? "ar" : "en-GB", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(date);
}
