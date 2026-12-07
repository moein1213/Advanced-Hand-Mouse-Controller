# LinkedIn Showcase Post Templates (Advanced Hand Mouse Controller v1.0.0)

Below are ready-to-publish English and Persian LinkedIn posts along with recommended screenshots to attach from `docs/images/`.

---

## Option 1: English Post (Technical & Portfolio-Focused)

**Headline / Hook:**
I built a privacy-first Windows hand-tracking mouse controller in Python (OpenCV, MediaPipe, PyAutoGUI & Win32 APIs) that processes webcam frames strictly in RAM with zero preview windows and zero cloud uploads.

**Body:**
Most webcam gesture demos fall apart in everyday Windows workflows: raw landmark noise jitters the cursor, single-frame detection drops trigger phantom clicks, unmodified single-key shortcuts collide with IDEs and browsers, and MediaPipe's native C++ loader crashes on Windows when the project sits inside non-ASCII paths.

To make webcam-based desktop control practical and maintainable, I engineered **Advanced Hand Mouse Controller v1.0.0**:

- **Zero-Preview RAM-Only Pipeline:** Probes `dshow` / `msmf` cameras up to 1080p, recovers cleanly from transient frame drops, and keeps every frame strictly in memory without opening a preview window or saving images to disk.
- **Jitter-Free Motion & Hysteresis Gestures:** Combines a One Euro filter, smoothstep velocity acceleration, and pixel dead zones with 3-frame stabilization and dual pinch thresholds (`left click`, `double click`, `drag & drop`, `right click`, `palm swipe scroll`, and `two-hand zoom`).
- **Conflict-Free Win32 Global Shortcuts:** Registers `Ctrl+Alt+Shift+<key>` via Win32 `RegisterHotKey` (`F`, `F6`, `F8`, `F9`, `P`, `C`, `Q`) inside a single-instance mutex supervisor so normal keys pass straight to active apps.
- **Pure-ASCII MediaPipe Junction Bridge:** Detects non-ASCII Windows workspace or username paths automatically and creates a clean NTFS junction under an ASCII directory so MediaPipe graphs load reliably.
- **Accessible 6-Language Settings UI & Engineering Guardrails:** Built a Tkinter control center (`English` default + live RTL `Persian` and `Arabic` switching, `Spanish`, `German`, `Turkish`) verified for WCAG 2.2 AA contrast, strict HTTPS link allowlisting, Clean Architecture dependency boundaries, cyclomatic complexity `<= 10`, and 64 passing automated tests in CI.

Check out the full source code, architecture diagram, and portable setup tools on GitHub:
https://github.com/moein1213/Advanced-Hand-Mouse-Controller

**Recommended Visuals to Attach (from `docs/images/`):**
1. `docs/images/settings_en_general.png` (Settings & Interaction Profiles)
2. `docs/images/settings_en_controls.png` (Global Shortcuts, Gestures & Active Area Calibration)
3. `docs/images/settings_en_diagnostics.png` (Offline Preflight Diagnostics & Privacy Guardrails)
4. `docs/images/settings_fa_rtl.png` (Live Persian RTL Mode with LTR-isolated attribution footer)

**Hashtags:**
`#Python #ComputerVision #MediaPipe #OpenCV #WindowsDev #Accessibility #SoftwareArchitecture #CleanCode #OpenSource`

---

## Option 2: Persian Post (معرفی تخصصی پروژه به فارسی)

یکی از چالش‌های همیشگی ابزارهای کنترل ماوس با دوربین وب‌کم این است که لرزش طبیعی دست باعث پرش اشاره‌گر می‌شود، افت لحظه‌ای تشخیص دست کلیک اشتباه ایجاد می‌کند، باز ماندن پنجره دوربین حریم خصوصی کاربر را به خطر می‌اندازد و در ویندوزهای فارسی، وجود کاراکتر غیرانگلیسی در مسیر پروژه باعث خطای لود شدن مدل‌های `MediaPipe` می‌شود.

برای حل اصولی این موارد، نسخه اول **Advanced Hand Mouse Controller** را با پایتون، `OpenCV`، `MediaPipe`، `PyAutoGUI` و رابط مستقیم `Win32 API` پیاده‌سازی کردم:

✅ **پردازش کاملاً محلی در حافظه RAM بدون پیش‌نمایش دوربین:** هیچ پنجره تصویری باز نمی‌شود، هیچ فریمی روی دیسک ذخیره نمی‌شود و هیچ داده‌ای به شبکه ارسال نمی‌گردد.
✅ **حرکت نرم و ژست‌های پایدار با Hysteresis:** ترکیب فیلتر `One Euro`، شتاب‌دهی سرعت‌محور و Dead Zone برای حرکت دقیق، همراه با تشخیص پایدار کلیک چپ، دابل کلیک، Drag & Drop، کلیک راست، اسکرول و زوم دو دستی.
✅ **میانبرهای سراسری بدون تداخل با برنامه‌ها:** ثبت ترکیب‌های `Ctrl+Alt+Shift+<key>` از طریق `Win32 RegisterHotKey` تا کلیدهای عادی مرورگر و ویرایشگر کد دست‌نخورده بمانند.
✅ **حل خودکار خطای مسیر غیرانگلیسی در ویندوز (`mp_runtime.py`):** ساخت خودکار NTFS Junction روی مسیر ASCII برای اجرای بدون خطای MediaPipe در پوشه‌ها و نام‌های کاربری فارسی.
✅ **پنل تنظیمات ۶ زبانه با پشتیبانی زنده RTL و استانداردهای مهندسی:** دارای زبان انگلیسی (پیش‌فرض)، فارسی، عربی، اسپانیایی، آلمانی و ترکی؛ همراه با بررسی کنتراست WCAG 2.2 AA، کنترل سخت‌گیرانه لینک‌های HTTPS، جداسازی معماری تمیز، پیچیدگی سیکلوماتیک زیر ۱۰ و ۶۴ تست خودکار پاس‌شده در CI.

کد منبع کامل، نمودار معماری و راهنمای راه‌اندازی پورتابل در گیت‌هاب قابل مشاهده است:
https://github.com/moein1213/Advanced-Hand-Mouse-Controller

#برنامه_نویسی #پایتون #بینایی_ماشین #هوش_مصنوعی #ویندوز #معماری_نرم_افزار #Python #ComputerVision #OpenCV #MediaPipe #OpenSource
