<p align="center">
  <a href="https://urilev.com"><img src="https://urilev.com/wp-content/uploads/2026/10/fav_alef-512-300x300.png" width="96" alt="Uri Lev"></a>
</p>

<h1 align="center">secure-skill-installer</h1>

<p align="center">סקיל ל-Claude שבודק כל סקיל, פלאגין או סוכן לפני שהוא מותקן אצלכם<br>
מאת <a href="https://urilev.com">אורי לוינשטיין · urilev.com</a></p>

<div dir="rtl">

## למה צריך את זה

כשמתקינים סקיל, Claude מבצע את ההוראות שבו כאילו אתם כתבתם אותן. סקיל ממקור לא מוכר עלול לכלול הוראות מזיקות, כמו שליחת מידע החוצה או מחיקת קבצים. הסקיל הזה קורא ובודק כל סקיל לפני ההתקנה, ומתקין רק אחרי שאישרתם.

## מה הוא עושה

1. **סורק בלי להריץ.** מוריד את הסקיל לתיקייה מבודדת, מריץ סורק סטטי וקורא כל קובץ במלואו.
2. **מדווח בעברית פשוטה.** מה הסקיל עושה ולמי הוא מתאים, אילו חשבונות והרשאות הוא צריך, האם הוא מריץ פקודות, שולח מידע החוצה, מוחק מידע או דורש שירות בתשלום, מה חשוד ומה לא נבדק.
3. **עוצר לאישור.** לא מתקין שום דבר לפני שאתם מאשרים.
4. **מתקין ומפיץ.** רק את מה שאושר, ל-Claude (אתר, אפליקציה, תוסף Chrome), Claude Code, Antigravity ו-Gemini CLI. סקיל קיים באותו שם לא נמחק אלא עובר לגיבוי.

## מה בפנים

| קובץ | תפקיד |
|---|---|
| `SKILL.md` | ההוראות לסוכן |
| `scripts/scan_skill.py` | סורק סטטי (Python, בלי ספריות חיצוניות): תווים נסתרים, הורדה והרצה, גישה לסודות, שינוי הגדרות סוכן, ניסיונות השתלטות על ההוראות, שליחה החוצה, קישורי שותפים |
| `scripts/install_local.sh` | התקנה מקומית לכל הכלים, עם גיבוי ואפשרות `--skip` |
| `scripts/make_bundle.py` | אריזה לקובץ `.skill` לכל סקיל וחבילה להתקנה במחשב |
| `agents/skill-auditor.md` | סוכן קריאה-בלבד ל-Claude Code לבדיקה מקבילה של חבילות גדולות |
| `references/report-template.md` | תבנית הדוח |

## התקנה

**Claude באתר ובאפליקציה:** הורידו את `secure-skill-installer.zip` מהמאגר, ואז בהגדרות → Capabilities → Skills העלו אותו.

**Claude Code, Antigravity ו-Gemini CLI (Mac/Linux):**

</div>

```bash
git clone https://github.com/uritron/secure-skill-installer.git
bash secure-skill-installer/secure-skill-installer/scripts/install_local.sh secure-skill-installer --agent secure-skill-installer/secure-skill-installer/agents/skill-auditor.md
```

<div dir="rtl">

**הפעלה:** צרפו קובץ או קישור של סקיל וכתבו "התקן סקיל".

## חשוב לדעת

- **אין הבטחה לבטיחות.** הדוח מפרט מה נבדק ומה לא, וההחלטה אם להתקין היא שלכם.
- **הסריקה האוטומטית היא רק שלב ראשון.** היא מאתרת דפוסים חשודים בקוד, אבל לא הוראות מזיקות שכתובות במילים. לכן Claude קורא כל קובץ במלואו.
- **שום דבר לא קורה בלי אישור.** הסקיל לא מתקין, לא מחבר חשבונות, לא מכניס מפתחות API ולא מפעיל שירות בתשלום לפני שאישרתם.
- **התקנה לא שולחת הודעות.** במהלך התקנה הסקיל לא שולח מיילים או הודעות ולא משנה את היומן, גם לא באישור.

</div>

---

### English

A Claude skill that puts a security review in front of every third-party skill, plugin or agent you install. It quarantines the package, runs a static scanner, reads every file in full without executing anything, reports in plain language, waits for your approval, then installs only what you approved to Claude (web, desktop, Chrome), Claude Code, Antigravity and Gemini CLI. Existing skills with the same name are backed up, never deleted. It never promises a skill is safe.

**License:** MIT · **Author:** [Uri Lev (אורי לוינשטיין) · urilev.com](https://urilev.com)
