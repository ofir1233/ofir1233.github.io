# דפי שירות ומדריכים

דף חדש הוא קובץ JSON אחד ב-`seo/pages/<slug>.json`. אחרי כל שינוי: `python3 seo/build.py` (או `--check` לבדיקה בלבד).
המסגרת (תפריט, סוף הדף, תחתית) נלקחת מ-`aftercare.html`, העיצוב מ-`assets/css/site.css`. את ה-HTML שנוצר לא עורכים ביד.

## השדות

`slug`, `kind` (`service` או `guide`), `primary_keyword`, `secondary_keywords`, `title`, `description`, `h1`, `kicker` (שורה קטנה באנגלית),
`crumb` (השם הקצר), `lead`, `summary` (התשובה הקצרה, 25 עד 90 מילים), `facts` (זוגות), `image` (`src`, `alt`, `caption`),
`whatsapp_text`, `whatsapp_kind` (`piercing`, `gift` וכו', לפי `TEXTS` ב-`site.js`), `button`, `sections` (`h2`, `body`), `faq` (`q`, `a`),
`related`, `geo_question` (השאלה שנבדקת ב-AI), `lastmod`, ובשירות גם `service_name`.
בטקסט: `[מילים](קישור)`, `**מודגש**`, פסקה ששורותיה מתחילות ב-`- ` היא רשימה.

## כללים

- פרט שעוד לא אושר נכתב `[ככה]`. הוא מסומן בדף ולא נמסר לגוגל. לא ממציאים מחיר, שעה, ביקורת, או מי עשה קעקוע.
- הבנייה נעצרת אם שני דפים על אותו חיפוש, פחות מ-350 מילים, פחות מ-4 שאלות, יותר מ-12% ניסוח משותף, או קישור ותמונה שלא קיימים.
- `manifest.json` נכתב לבד, ומערכת הניהול קוראת ממנו את רשימת הדפים.

## פתיחה לגוגל

האתר סגור (`"open_to_search": false`). אחרי שיש דומיין וכל הפרטים: ב-`site.json` מעבירים את הכתובת הישנה ל-`old_base_url`,
כותבים את החדשה ב-`base_url`, מסמנים `true` ובונים. זה מוריד את החסימה מכל הדפים וכותב `sitemap.xml`, `robots.txt` ו-`llms.txt`.
הבנייה מסרבת כל עוד נשאר באתר פרט חסר מסומן.

## מדידה

`GA4_ID` בראש `assets/js/site.js` ריק, ולכן שום דבר לא נמדד עדיין. אחרי שממלאים, נמדדים רק מבקרים שאישרו עוגיות.
האירועים: `whatsapp_click`, `phone_click`, `directions_click`, `instagram_click`, `heard_about_us`, `newsletter_signup`.
מכשיר שנפתח פעם אחת עם `?jelly-us=1` לא נמדד. לא שולחים את הקישור הזה ללקוחות.
