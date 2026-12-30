"""Interface translations: English -> Hindi, Arabic.

Single source of truth for the language packs. Run

    python scripts/i18n_strings.py

to regenerate src/job_hunting_agent/static/ui/i18n/ar.js (Hindi is kept in
the table but not published; see ENABLED_PACKS). Keys are the
exact English text a page shows (whitespace collapsed). Job data, resumes,
questions and AI feedback are content, not interface, and stay in English.

Rows are tab separated: English<TAB>Hindi<TAB>Arabic.
"""

from __future__ import annotations

import json
from pathlib import Path

STRINGS = r"""
Job Hunting Agent	जॉब हंटिंग एजेंट	وكيل البحث عن عمل
Resume to offer	रिज़्यूमे से ऑफ़र तक	من السيرة الذاتية إلى العرض
Skip to content	सामग्री पर जाएँ	انتقل إلى المحتوى
Main navigation	मुख्य नेविगेशन	التنقل الرئيسي
Open navigation	नेविगेशन खोलें	فتح التنقل
Workspace	वर्कस्पेस	مساحة العمل
Practice	अभ्यास	التدريب
Account	खाता	الحساب
Overview	अवलोकन	نظرة عامة
Run & profile	रन और प्रोफ़ाइल	التشغيل والملف الشخصي
Run and profile	रन और प्रोफ़ाइल	التشغيل والملف الشخصي
Job leads	जॉब लीड्स	فرص العمل
Resume & ATS	रिज़्यूमे और ATS	السيرة الذاتية وATS
Resume and ATS	रिज़्यूमे और ATS	السيرة الذاتية وATS
Approvals	स्वीकृतियाँ	الموافقات
Mock Test	मॉक टेस्ट	اختبار تجريبي
Mock Interview	मॉक इंटरव्यू	مقابلة تجريبية
Progress reports	प्रगति रिपोर्ट	تقارير التقدم
Progress Reports	प्रगति रिपोर्ट	تقارير التقدم
Privacy & my data	गोपनीयता और मेरा डेटा	الخصوصية وبياناتي
Admin metrics	एडमिन मेट्रिक्स	مقاييس المسؤول
Dashboard	डैशबोर्ड	لوحة التحكم
Sign out	साइन आउट	تسجيل الخروج
Sign in	साइन इन	تسجيل الدخول
Language	भाषा	اللغة
Run agent	एजेंट चलाएँ	تشغيل الوكيل
Switch to light theme	लाइट थीम पर जाएँ	التبديل إلى المظهر الفاتح
Switch to dark theme	डार्क थीम पर जाएँ	التبديل إلى المظهر الداكن
Light theme	लाइट थीम	المظهر الفاتح
Dark theme	डार्क थीम	المظهر الداكن
Dismiss	बंद करें	إغلاق
Close	बंद करें	إغلاق
Loading…	लोड हो रहा है…	جارٍ التحميل…
Request failed.	अनुरोध विफल रहा।	فشل الطلب.
Welcome	स्वागत है	مرحبًا
Good morning	सुप्रभात	صباح الخير
Good afternoon	नमस्कार	مساء الخير
Good evening	शुभ संध्या	مساء الخير
No ATS score yet	अभी कोई ATS स्कोर नहीं	لا توجد درجة ATS بعد
No score yet	अभी कोई स्कोर नहीं	لا توجد درجة بعد
ATS score	ATS स्कोर	درجة ATS
of 100	100 में से	من 100
Upload your resume to get an ATS score, matched job leads, a tailored resume for every lead and recruiter-ready drafts.	ATS स्कोर, मेल खाती जॉब लीड्स, हर लीड के लिए अनुकूलित रिज़्यूमे और रिक्रूटर के लिए तैयार ड्राफ़्ट पाने के लिए अपना रिज़्यूमे अपलोड करें।	ارفع سيرتك الذاتية لتحصل على درجة ATS وفرص عمل مطابقة وسيرة ذاتية مخصصة لكل فرصة ومسودات جاهزة لمسؤولي التوظيف.
Upload resume and run	रिज़्यूमे अपलोड करें और चलाएँ	ارفع السيرة الذاتية وشغّل
Run again	फिर से चलाएँ	التشغيل مجددًا
View job leads	जॉब लीड्स देखें	عرض فرص العمل
Latest run	नवीनतम रन	آخر تشغيل
Job leads in the latest run	नवीनतम रन में जॉब लीड्स	فرص العمل في آخر تشغيل
Strong matches (70% and up)	मज़बूत मिलान (70% और ऊपर)	تطابقات قوية (70% فأكثر)
Drafts ready	तैयार ड्राफ़्ट	مسودات جاهزة
Emails waiting for approval	स्वीकृति की प्रतीक्षा में ईमेल	رسائل بانتظار الموافقة
Next best actions	अगले सबसे अच्छे कदम	أفضل الخطوات التالية
Top matches	सबसे अच्छे मिलान	أفضل التطابقات
All leads	सभी लीड्स	كل الفرص
Open	खोलें	فتح
Job sources	जॉब स्रोत	مصادر الوظائف
Job sources active	सक्रिय जॉब स्रोत	مصادر وظائف نشطة
Daily automation	दैनिक ऑटोमेशन	الأتمتة اليومية
Change	बदलें	تغيير
Scheduled	शेड्यूल किया गया	مجدول
Off	बंद	متوقف
Last run failed	पिछला रन विफल रहा	فشل آخر تشغيل
Set a daily time on Run & profile to get fresh leads every day.	हर दिन नई लीड्स पाने के लिए रन और प्रोफ़ाइल में दैनिक समय सेट करें।	حدّد وقتًا يوميًا في التشغيل والملف الشخصي لتحصل على فرص جديدة كل يوم.
No leads yet	अभी कोई लीड नहीं	لا توجد فرص بعد
Run the agent to see your best matches here.	अपने सबसे अच्छे मिलान यहाँ देखने के लिए एजेंट चलाएँ।	شغّل الوكيل لترى أفضل التطابقات هنا.
Start a run	रन शुरू करें	ابدأ تشغيلًا
Accept the privacy notice	गोपनीयता सूचना स्वीकार करें	اقبل إشعار الخصوصية
Runs need your consent before your resume is processed.	आपके रिज़्यूमे को प्रोसेस करने से पहले आपकी सहमति ज़रूरी है।	تحتاج عمليات التشغيل إلى موافقتك قبل معالجة سيرتك الذاتية.
Review notice	सूचना देखें	مراجعة الإشعار
Nothing reaches a recruiter until you approve it.	आपकी स्वीकृति के बिना कुछ भी रिक्रूटर तक नहीं पहुँचता।	لا يصل شيء إلى مسؤول التوظيف حتى توافق عليه.
Review	देखें	مراجعة
See fixes	सुधार देखें	عرض التحسينات
Schedule a daily run	दैनिक रन शेड्यूल करें	جدولة تشغيل يومي
Fresh leads and drafts every day at a time you choose.	आपके चुने समय पर हर दिन नई लीड्स और ड्राफ़्ट।	فرص ومسودات جديدة كل يوم في الوقت الذي تختاره.
Schedule	शेड्यूल करें	جدولة
Rate a few leads	कुछ लीड्स को रेट करें	قيّم بعض الفرص
Marking leads relevant or not sharpens your matches.	लीड्स को प्रासंगिक या अप्रासंगिक चिह्नित करने से आपके मिलान बेहतर होते हैं।	تحديد الفرص المناسبة وغير المناسبة يحسّن تطابقاتك.
Rate leads	लीड्स रेट करें	تقييم الفرص
Upload your resume and run the agent	अपना रिज़्यूमे अपलोड करें और एजेंट चलाएँ	ارفع سيرتك الذاتية وشغّل الوكيل
It scores your resume and finds matching jobs in about a minute.	यह लगभग एक मिनट में आपके रिज़्यूमे को स्कोर करता है और मेल खाती नौकरियाँ ढूँढता है।	يقيّم سيرتك الذاتية ويجد الوظائف المطابقة في نحو دقيقة.
Top match	सबसे अच्छा मिलान	أفضل تطابق
Run the agent	एजेंट चलाएँ	شغّل الوكيل
Your resume and search settings. Run once now, or schedule a daily run that finds fresh leads and drafts automatically.	आपका रिज़्यूमे और खोज सेटिंग्स। अभी एक बार चलाएँ, या दैनिक रन शेड्यूल करें जो अपने-आप नई लीड्स और ड्राफ़्ट ढूँढे।	سيرتك الذاتية وإعدادات البحث. شغّل مرة الآن، أو جدول تشغيلًا يوميًا يجد فرصًا ومسودات جديدة تلقائيًا.
Resume	रिज़्यूमे	السيرة الذاتية
Drop your resume here or choose a file	अपना रिज़्यूमे यहाँ छोड़ें या फ़ाइल चुनें	أفلت سيرتك الذاتية هنا أو اختر ملفًا
PDF, DOCX, TXT or Markdown	PDF, DOCX, TXT या Markdown	PDF أو DOCX أو TXT أو Markdown
No resume saved yet. Upload one for your first run.	अभी कोई रिज़्यूमे सेव नहीं है। पहले रन के लिए एक अपलोड करें।	لا توجد سيرة ذاتية محفوظة بعد. ارفع واحدة لأول تشغيل.
Candidate	उम्मीदवार	المرشح
Name	नाम	الاسم
Phone	फ़ोन	الهاتف
Email	ईमेल	البريد الإلكتروني
LinkedIn profile URL	LinkedIn प्रोफ़ाइल URL	رابط ملف LinkedIn
Naukri profile URL	Naukri प्रोफ़ाइल URL	رابط ملف Naukri
Optional	वैकल्पिक	اختياري
These links are added to your recruiter email drafts so recruiters can view your profiles. Your LinkedIn link is also used on the ATS resume if your uploaded resume has no contact details. They are not used to sign in to or search LinkedIn or Naukri; jobs are found from your target roles, skills, locations and experience.	ये लिंक आपके रिक्रूटर ईमेल ड्राफ़्ट में जोड़े जाते हैं ताकि रिक्रूटर आपकी प्रोफ़ाइल देख सकें। अगर अपलोड किए रिज़्यूमे में संपर्क विवरण नहीं है, तो LinkedIn लिंक ATS रिज़्यूमे में भी जोड़ा जाता है। इनसे LinkedIn या Naukri में साइन इन या खोज नहीं की जाती; नौकरियाँ आपकी लक्षित भूमिकाओं, कौशल, स्थानों और अनुभव से ढूँढी जाती हैं।	تُضاف هذه الروابط إلى مسودات رسائلك لمسؤولي التوظيف ليتمكنوا من رؤية ملفاتك. ويُستخدم رابط LinkedIn أيضًا في سيرة ATS إذا لم تتضمن سيرتك المرفوعة بيانات اتصال. لا تُستخدم لتسجيل الدخول إلى LinkedIn أو Naukri أو البحث فيهما؛ فالوظائف تُوجد من الأدوار المستهدفة والمهارات والمواقع والخبرة.
Search	खोज	البحث
Target roles	लक्षित भूमिकाएँ	الأدوار المستهدفة
Comma separated, for example Data Engineer, Analytics Engineer	कॉमा से अलग करें, जैसे Data Engineer, Analytics Engineer	مفصولة بفواصل، مثل Data Engineer, Analytics Engineer
Locations	स्थान	المواقع
Skills	कौशल	المهارات
Experience (years)	अनुभव (वर्ष)	الخبرة (بالسنوات)
Max jobs per source	प्रति स्रोत अधिकतम नौकरियाँ	الحد الأقصى للوظائف لكل مصدر
Application mode	आवेदन मोड	وضع التقديم
Draft only	केवल ड्राफ़्ट	مسودة فقط
Email recruiters after my approval	मेरी स्वीकृति के बाद रिक्रूटर को ईमेल करें	راسل مسؤولي التوظيف بعد موافقتي
Enter 0 if you are a fresher. Experience sets portal filters; it never adds experience to your ATS report or resume.	फ्रेशर हैं तो 0 लिखें। अनुभव से पोर्टल फ़िल्टर तय होते हैं; यह आपकी ATS रिपोर्ट या रिज़्यूमे में अनुभव नहीं जोड़ता।	أدخل 0 إذا كنت حديث التخرج. تضبط الخبرة فلاتر البوابات؛ ولا تضيف أي خبرة إلى تقرير ATS أو سيرتك الذاتية.
Job description	जॉब विवरण	الوصف الوظيفي
Optional. Paste one to check keywords, required skills and screening risks.	वैकल्पिक। कीवर्ड, ज़रूरी कौशल और स्क्रीनिंग जोखिम जाँचने के लिए एक पेस्ट करें।	اختياري. الصق وصفًا لفحص الكلمات المفتاحية والمهارات المطلوبة ومخاطر الفرز.
Paste the target job description	लक्षित जॉब विवरण पेस्ट करें	الصق الوصف الوظيفي المستهدف
Daily time	दैनिक समय	الوقت اليومي
Daily time (IST)	दैनिक समय (IST)	الوقت اليومي (بتوقيت الهند)
Needed for Schedule Daily Run	दैनिक रन शेड्यूल करने के लिए ज़रूरी	مطلوب لجدولة التشغيل اليومي
Schedule Daily Run saves this resume and runs the agent every day at this time in India Standard Time (IST, Asia/Kolkata). Schedules survive server restarts.	दैनिक रन शेड्यूल करने पर यह रिज़्यूमे सेव होता है और एजेंट हर दिन इस समय भारतीय मानक समय (IST, Asia/Kolkata) के अनुसार चलता है। सर्वर रीस्टार्ट होने पर भी शेड्यूल बना रहता है।	تحفظ جدولة التشغيل اليومي هذه السيرة الذاتية وتشغّل الوكيل كل يوم في هذا الوقت بتوقيت الهند القياسي (Asia/Kolkata). وتبقى الجداول بعد إعادة تشغيل الخادم.
Schedule Daily Run	दैनिक रन शेड्यूल करें	جدولة التشغيل اليومي
Stop Daily Run	दैनिक रन रोकें	إيقاف التشغيل اليومي
Run progress	रन की प्रगति	تقدّم التشغيل
Nothing is sent without you. In Email mode each recruiter email waits in Approvals: review, edit, approve, and you still have a short undo window. Daily limits stop accidental mass emails.	आपके बिना कुछ नहीं भेजा जाता। ईमेल मोड में हर रिक्रूटर ईमेल स्वीकृतियों में रुकता है: देखें, बदलें, स्वीकृत करें, और फिर भी थोड़े समय तक पूर्ववत कर सकते हैं। दैनिक सीमाएँ गलती से बहुत सारे ईमेल जाने से रोकती हैं।	لا يُرسل شيء بدونك. في وضع البريد تنتظر كل رسالة في الموافقات: راجع، عدّل، وافق، ويبقى لديك وقت قصير للتراجع. وتمنع الحدود اليومية الإرسال الجماعي عن طريق الخطأ.
Fill in the required details	ज़रूरी विवरण भरें	أكمل البيانات المطلوبة
The agent can run once these are complete:	ये पूरे होने के बाद एजेंट चल सकता है:	يمكن تشغيل الوكيل بعد إكمال ما يلي:
Fill in now	अभी भरें	أكمل الآن
Upload your resume	अपना रिज़्यूमे अपलोड करें	ارفع سيرتك الذاتية
Privacy notice consent	गोपनीयता सूचना की सहमति	الموافقة على إشعار الخصوصية
Accept the privacy notice to continue	जारी रखने के लिए गोपनीयता सूचना स्वीकार करें	اقبل إشعار الخصوصية للمتابعة
Enter a valid phone number (7 to 15 digits, for example +91 98765 43210)	मान्य फ़ोन नंबर दर्ज करें (7 से 15 अंक, जैसे +91 98765 43210)	أدخل رقم هاتف صحيحًا (من 7 إلى 15 رقمًا، مثل +91 98765 43210)
Enter a valid phone number (7 to 15 digits, for example +91 98765 43210).	मान्य फ़ोन नंबर दर्ज करें (7 से 15 अंक, जैसे +91 98765 43210)।	أدخل رقم هاتف صحيحًا (من 7 إلى 15 رقمًا، مثل +91 98765 43210).
Experience (years) must be a number from 0 to 50	अनुभव (वर्ष) 0 से 50 के बीच की संख्या होनी चाहिए	يجب أن تكون الخبرة (بالسنوات) رقمًا من 0 إلى 50
Experience (years) must be a number from 0 to 50.	अनुभव (वर्ष) 0 से 50 के बीच की संख्या होनी चाहिए।	يجب أن تكون الخبرة (بالسنوات) رقمًا من 0 إلى 50.
Max jobs per source must be from 1 to 50	प्रति स्रोत अधिकतम नौकरियाँ 1 से 50 के बीच होनी चाहिए	يجب أن يكون الحد الأقصى للوظائف لكل مصدر من 1 إلى 50
Max jobs per source must be from 1 to 50.	प्रति स्रोत अधिकतम नौकरियाँ 1 से 50 के बीच होनी चाहिए।	يجب أن يكون الحد الأقصى للوظائف لكل مصدر من 1 إلى 50.
Daily time is required to schedule a daily run	दैनिक रन शेड्यूल करने के लिए दैनिक समय ज़रूरी है	الوقت اليومي مطلوب لجدولة تشغيل يومي
Daily time is required to schedule the agent.	एजेंट शेड्यूल करने के लिए दैनिक समय ज़रूरी है।	الوقت اليومي مطلوب لجدولة الوكيل.
Upload a resume before running or scheduling the agent.	एजेंट चलाने या शेड्यूल करने से पहले रिज़्यूमे अपलोड करें।	ارفع سيرة ذاتية قبل تشغيل الوكيل أو جدولته.
Upload a PDF, DOCX, TXT, or MD resume.	PDF, DOCX, TXT या MD रिज़्यूमे अपलोड करें।	ارفع سيرة ذاتية بصيغة PDF أو DOCX أو TXT أو MD.
Please accept the privacy notice before uploading or processing your resume.	रिज़्यूमे अपलोड या प्रोसेस करने से पहले कृपया गोपनीयता सूचना स्वीकार करें।	يرجى قبول إشعار الخصوصية قبل رفع سيرتك الذاتية أو معالجتها.
Running…	चल रहा है…	قيد التشغيل…
Scoring your resume	आपके रिज़्यूमे को स्कोर किया जा रहा है	تقييم سيرتك الذاتية
Searching LinkedIn, Naukri and job boards	LinkedIn, Naukri और जॉब बोर्ड में खोज जारी है	البحث في LinkedIn وNaukri ومواقع الوظائف
Ranking jobs and preparing application drafts	नौकरियों की रैंकिंग और आवेदन ड्राफ़्ट तैयार किए जा रहे हैं	ترتيب الوظائف وإعداد مسودات التقديم
Results ready	परिणाम तैयार	النتائج جاهزة
Run failed.	रन विफल रहा।	فشل التشغيل.
Run failed. Check the server log and try again.	रन विफल रहा। सर्वर लॉग देखें और फिर कोशिश करें।	فشل التشغيل. تحقق من سجل الخادم وحاول مجددًا.
Schedule failed.	शेड्यूल विफल रहा।	فشلت الجدولة.
Scheduling failed.	शेड्यूल करना विफल रहा।	فشلت الجدولة.
Daily run stopped.	दैनिक रन रोक दिया गया।	تم إيقاف التشغيل اليومي.
The daily run is still active.	दैनिक रन अभी भी सक्रिय है।	التشغيل اليومي لا يزال نشطًا.
Timezone	टाइमज़ोन	المنطقة الزمنية
Next run	अगला रन	التشغيل التالي
Last run	पिछला रन	آخر تشغيل
Not set	सेट नहीं	غير محدد
Not scheduled	शेड्यूल नहीं	غير مجدول
No run yet	अभी कोई रन नहीं	لا يوجد تشغيل بعد
Individual postings matched by role, skills and location. Experience is checked when a posting states it; otherwise it is marked unverified for your review.	भूमिका, कौशल और स्थान से मेल खाती अलग-अलग पोस्टिंग। पोस्टिंग में अनुभव लिखा हो तो उसकी जाँच होती है; नहीं तो उसे आपकी समीक्षा के लिए असत्यापित चिह्नित किया जाता है।	إعلانات فردية مطابقة حسب الدور والمهارات والموقع. تُفحص الخبرة عندما يذكرها الإعلان؛ وإلا تُعلَّم بأنها غير مؤكدة لمراجعتك.
Layout	लेआउट	التخطيط
List	सूची	قائمة
Table	तालिका	جدول
Title, company, skill or location	पद, कंपनी, कौशल या स्थान	المسمى أو الشركة أو المهارة أو الموقع
Source	स्रोत	المصدر
All sources	सभी स्रोत	كل المصادر
Minimum match	न्यूनतम मिलान	الحد الأدنى للتطابق
Sort	क्रम	الترتيب
Best match	सबसे अच्छा मिलान	الأفضل تطابقًا
Newest	सबसे नया	الأحدث
Company A to Z	कंपनी A से Z	الشركة من A إلى Z
Open job	जॉब खोलें	فتح الوظيفة
(opens in a new tab)	(नए टैब में खुलता है)	(يفتح في علامة تبويب جديدة)
Prepare tailored resume	अनुकूलित रिज़्यूमे तैयार करें	إعداد سيرة ذاتية مخصصة
Preparing resume…	रिज़्यूमे तैयार हो रहा है…	جارٍ إعداد السيرة الذاتية…
Retry tailored resume	अनुकूलित रिज़्यूमे फिर से आज़माएँ	إعادة محاولة السيرة المخصصة
Tailored resume	अनुकूलित रिज़्यूमे	سيرة ذاتية مخصصة
What changed in this resume	इस रिज़्यूमे में क्या बदला	ما الذي تغيّر في هذه السيرة
Relevant	प्रासंगिक	مناسبة
Not relevant…	प्रासंगिक नहीं…	غير مناسبة…
Saved	सेव हुआ	تم الحفظ
Saving…	सेव हो रहा है…	جارٍ الحفظ…
Saved. Thanks, this improves your matches.	सेव हुआ। धन्यवाद, इससे आपके मिलान बेहतर होंगे।	تم الحفظ. شكرًا، هذا يحسّن تطابقاتك.
Could not save.	सेव नहीं हो सका।	تعذّر الحفظ.
Wrong role	गलत भूमिका	دور غير مناسب
Wrong location	गलत स्थान	موقع غير مناسب
Wrong seniority	गलत वरिष्ठता स्तर	مستوى أقدمية غير مناسب
Skills do not match	कौशल मेल नहीं खाते	المهارات غير متطابقة
Salary	वेतन	الراتب
Company	कंपनी	الشركة
Duplicate	डुप्लिकेट	مكررة
Expired / closed	समाप्त / बंद	منتهية / مغلقة
Other	अन्य	أخرى
Matched	मेल खाते	متطابقة
Missing	कमी	ناقصة
Additional Skills	अतिरिक्त कौशल	مهارات إضافية
No source-backed additions	स्रोत-समर्थित कोई जोड़ नहीं	لا إضافات مدعومة بمصدر
All supported job skills are already listed	जॉब के सभी समर्थित कौशल पहले से सूचीबद्ध हैं	كل مهارات الوظيفة المدعومة مدرجة بالفعل
No resume evidence for the remaining job skills	बाकी जॉब कौशल के लिए रिज़्यूमे में कोई प्रमाण नहीं	لا دليل في السيرة على مهارات الوظيفة المتبقية
No specific skills found in this posting	इस पोस्टिंग में कोई विशेष कौशल नहीं मिला	لم يُعثر على مهارات محددة في هذا الإعلان
Description unavailable, check the posting	विवरण उपलब्ध नहीं, पोस्टिंग देखें	الوصف غير متاح، راجع الإعلان
Validated API	सत्यापित API	واجهة API موثّقة
Public discovery	सार्वजनिक खोज	اكتشاف عام
Job board	जॉब बोर्ड	موقع وظائف
Entry level	एंट्री लेवल	مستوى مبتدئ
Experience not stated	अनुभव नहीं बताया गया	الخبرة غير مذكورة
date verified	तारीख सत्यापित	التاريخ مؤكد
date unverified	तारीख असत्यापित	التاريخ غير مؤكد
remote	रिमोट	عن بُعد
hybrid	हाइब्रिड	هجين
onsite	ऑफ़िस से	من المكتب
full_time	फ़ुल-टाइम	دوام كامل
part_time	पार्ट-टाइम	دوام جزئي
internship	इंटर्नशिप	تدريب
contract	कॉन्ट्रैक्ट	عقد
freelance	फ़्रीलांस	عمل حر
temporary	अस्थायी	مؤقت
Target-role match	लक्षित भूमिका से मिलान	مطابقة الدور المستهدف
Skill match	कौशल मिलान	مطابقة المهارات
Location preference	स्थान पसंद	تفضيل الموقع
Remote available from your location	आपके स्थान से रिमोट उपलब्ध	متاح عن بُعد من موقعك
Compared with job description	जॉब विवरण से तुलना की गई	تمت المقارنة بالوصف الوظيفي
Experience fit	अनुभव के अनुरूप	مناسبة للخبرة
Experience requirement unverified	अनुभव की आवश्यकता असत्यापित	متطلب الخبرة غير مؤكد
Below your experience level	आपके अनुभव स्तर से नीचे	أقل من مستوى خبرتك
Posting date verified	पोस्टिंग की तारीख सत्यापित	تاريخ النشر مؤكد
Validated API source	सत्यापित API स्रोत	مصدر API موثّق
Description unavailable - confirm skills on posting	विवरण उपलब्ध नहीं - पोस्टिंग पर कौशल की पुष्टि करें	الوصف غير متاح - تأكد من المهارات في الإعلان
General profile relevance	सामान्य प्रोफ़ाइल प्रासंगिकता	ملاءمة عامة للملف
No job leads yet	अभी कोई जॉब लीड नहीं	لا توجد فرص عمل بعد
Run the agent with your resume and target roles to see matched postings here.	मेल खाती पोस्टिंग यहाँ देखने के लिए अपने रिज़्यूमे और लक्षित भूमिकाओं के साथ एजेंट चलाएँ।	شغّل الوكيل بسيرتك الذاتية والأدوار المستهدفة لترى الإعلانات المطابقة هنا.
No matching postings in this run	इस रन में कोई मेल खाती पोस्टिंग नहीं	لا إعلانات مطابقة في هذا التشغيل
Try a broader role or location, or search the portals below.	कोई व्यापक भूमिका या स्थान आज़माएँ, या नीचे दिए पोर्टल पर खोजें।	جرّب دورًا أو موقعًا أوسع، أو ابحث في البوابات أدناه.
Edit search	खोज बदलें	تعديل البحث
No leads match these filters	इन फ़िल्टर से कोई लीड मेल नहीं खाती	لا فرص تطابق هذه الفلاتر
Lower the minimum match or clear the search.	न्यूनतम मिलान कम करें या खोज साफ़ करें।	اخفض الحد الأدنى للتطابق أو امسح البحث.
Clear filters	फ़िल्टर साफ़ करें	مسح الفلاتر
Portal	पोर्टल	البوابة
Role & Location	भूमिका और स्थान	الدور والموقع
Match	मिलान	التطابق
Actions	कार्रवाइयाँ	الإجراءات
Loading jobs…	नौकरियाँ लोड हो रही हैं…	جارٍ تحميل الوظائف…
Unable to load more jobs.	और नौकरियाँ लोड नहीं हो सकीं।	تعذّر تحميل المزيد من الوظائف.
Unable to prepare resume.	रिज़्यूमे तैयार नहीं हो सका।	تعذّر إعداد السيرة الذاتية.
Unable to read resume status.	रिज़्यूमे की स्थिति पढ़ी नहीं जा सकी।	تعذّر قراءة حالة السيرة الذاتية.
Search more portals directly	सीधे और पोर्टल पर खोजें	ابحث مباشرة في بوابات أخرى
Indeed, Foundit and WorkIndia have no public job API, so these open the same search on their sites. With a Google for Jobs (JSearch) key their listings also appear above.	Indeed, Foundit और WorkIndia का कोई सार्वजनिक जॉब API नहीं है, इसलिए ये लिंक उनकी साइट पर वही खोज खोलते हैं। Google for Jobs (JSearch) कुंजी होने पर उनकी लिस्टिंग ऊपर भी दिखती हैं।	لا توفر Indeed وFoundit وWorkIndia واجهة API عامة للوظائف، لذا تفتح هذه الروابط البحث نفسه في مواقعها. ومع مفتاح Google for Jobs (JSearch) تظهر إعلاناتها أعلاه أيضًا.
How applicant tracking systems read your resume, what to fix first, and the validated ATS-ready resume to download.	एप्लिकेंट ट्रैकिंग सिस्टम आपका रिज़्यूमे कैसे पढ़ते हैं, पहले क्या सुधारें, और डाउनलोड के लिए सत्यापित ATS-तैयार रिज़्यूमे।	كيف تقرأ أنظمة تتبّع المتقدمين سيرتك الذاتية، وما يجب إصلاحه أولًا، والسيرة الجاهزة لـ ATS والموثّقة للتنزيل.
No ATS report yet	अभी कोई ATS रिपोर्ट नहीं	لا يوجد تقرير ATS بعد
Your score, the fixes that raise it and the ATS-ready resume downloads appear after your first run.	आपका स्कोर, उसे बढ़ाने वाले सुधार और ATS-तैयार रिज़्यूमे डाउनलोड आपके पहले रन के बाद दिखेंगे।	تظهر درجتك والتحسينات التي ترفعها وتنزيلات السيرة الجاهزة لـ ATS بعد أول تشغيل.
Confidence	विश्वास स्तर	الثقة
Estimated range	अनुमानित दायरा	النطاق التقديري
Text extraction	टेक्स्ट निष्कर्षण	استخراج النص
High	उच्च	مرتفعة
Moderate	मध्यम	متوسطة
Low	कम	منخفضة
not verified	सत्यापित नहीं	غير مؤكد
Resume improvements	रिज़्यूमे सुधार	تحسينات السيرة الذاتية
Score breakdown	स्कोर का विवरण	تفصيل الدرجة
No breakdown available.	कोई विवरण उपलब्ध नहीं।	لا يتوفر تفصيل.
Structure	संरचना	البنية
Skills & Keywords	कौशल और कीवर्ड	المهارات والكلمات المفتاحية
Experience & Projects	अनुभव और प्रोजेक्ट	الخبرة والمشاريع
Writing Quality	लेखन गुणवत्ता	جودة الكتابة
Missing keywords	छूटे हुए कीवर्ड	الكلمات المفتاحية الناقصة
No configured keywords are missing.	कोई कॉन्फ़िगर किया गया कीवर्ड नहीं छूटा है।	لا تنقص أي كلمات مفتاحية محددة.
Strengths	ताकतें	نقاط القوة
No major improvements found.	कोई बड़ा सुधार नहीं मिला।	لم يُعثر على تحسينات رئيسية.
Run with a job description for a sharper read.	और सटीक विश्लेषण के लिए जॉब विवरण के साथ चलाएँ।	شغّل مع وصف وظيفي لقراءة أدق.
ATS screening check against your job description	आपके जॉब विवरण के आधार पर ATS स्क्रीनिंग जाँच	فحص ATS مقابل الوصف الوظيفي
Job title appears in your resume	जॉब का पद आपके रिज़्यूमे में है	المسمى الوظيفي موجود في سيرتك
Job title partly matches	जॉब का पद आंशिक रूप से मेल खाता है	المسمى الوظيفي مطابق جزئيًا
Job title missing from your resume	जॉब का पद आपके रिज़्यूमे में नहीं है	المسمى الوظيفي غير موجود في سيرتك
Experience requirement met	अनुभव की आवश्यकता पूरी	متطلب الخبرة مستوفى
Experience slightly below the requirement	अनुभव आवश्यकता से थोड़ा कम	الخبرة أقل قليلًا من المطلوب
Experience below the requirement	अनुभव आवश्यकता से कम	الخبرة أقل من المطلوب
Experience	अनुभव	الخبرة
Risk:	जोखिम:	مخاطرة:
Run the agent to prepare a final ATS-friendly resume download.	अंतिम ATS-अनुकूल रिज़्यूमे डाउनलोड तैयार करने के लिए एजेंट चलाएँ।	شغّل الوكيل لإعداد سيرة نهائية متوافقة مع ATS للتنزيل.
Preparing the validated base resume…	सत्यापित मूल रिज़्यूमे तैयार हो रहा है…	جارٍ إعداد السيرة الأساسية الموثّقة…
Download ATS Resume DOCX	ATS रिज़्यूमे DOCX डाउनलोड करें	تنزيل سيرة ATS بصيغة DOCX
Download ATS Resume PDF	ATS रिज़्यूमे PDF डाउनलोड करें	تنزيل سيرة ATS بصيغة PDF
Each job lead also has its own tailored resume.	हर जॉब लीड का अपना अनुकूलित रिज़्यूमे भी है।	لكل فرصة عمل أيضًا سيرة ذاتية مخصصة.
Reusable Draft Message	दोबारा इस्तेमाल होने वाला ड्राफ़्ट संदेश	رسالة مسودة قابلة لإعادة الاستخدام
Reusable recruiter message	दोबारा इस्तेमाल होने वाला रिक्रूटर संदेश	رسالة قابلة لإعادة الاستخدام لمسؤولي التوظيف
Replace [Company Name] before applying to a selected job.	किसी चुनी गई जॉब पर आवेदन से पहले [Company Name] बदलें।	استبدل [Company Name] قبل التقديم على وظيفة مختارة.
Copy template	टेम्पलेट कॉपी करें	نسخ القالب
Template copied.	टेम्पलेट कॉपी हो गया।	تم نسخ القالب.
Press Ctrl+C (or Cmd+C) to copy the selected text.	चुना गया टेक्स्ट कॉपी करने के लिए Ctrl+C (या Cmd+C) दबाएँ।	اضغط Ctrl+C (أو Cmd+C) لنسخ النص المحدد.
No draft message was generated for this run.	इस रन के लिए कोई ड्राफ़्ट संदेश नहीं बना।	لم تُنشأ رسالة مسودة لهذا التشغيل.
No draft message was generated yet.	अभी कोई ड्राफ़्ट संदेश नहीं बना।	لم تُنشأ رسالة مسودة بعد.
No changes were recorded.	कोई बदलाव दर्ज नहीं हुआ।	لم تُسجَّل أي تغييرات.
What changed	क्या बदला	ما الذي تغيّر
Added skills and their evidence	जोड़े गए कौशल और उनके प्रमाण	المهارات المضافة وأدلتها
No employers, dates, degrees or metrics were changed.	कोई नियोक्ता, तारीख, डिग्री या आँकड़ा नहीं बदला गया।	لم يتغير أي صاحب عمل أو تاريخ أو شهادة أو رقم.
Download DOCX	DOCX डाउनलोड करें	تنزيل DOCX
Download PDF	PDF डाउनलोड करें	تنزيل PDF
Emails waiting for your approval	आपकी स्वीकृति की प्रतीक्षा में ईमेल	رسائل بانتظار موافقتك
Review the recipient and the exact text before anything is sent.	कुछ भी भेजने से पहले प्राप्तकर्ता और सटीक टेक्स्ट देखें।	راجع المستلم والنص بدقة قبل إرسال أي شيء.
No emails to review	समीक्षा के लिए कोई ईमेल नहीं	لا رسائل للمراجعة
Set Application mode to “Email recruiters after my approval” on Run & profile. Drafts appear here and nothing is sent until you approve.	रन और प्रोफ़ाइल में आवेदन मोड को “मेरी स्वीकृति के बाद रिक्रूटर को ईमेल करें” पर सेट करें। ड्राफ़्ट यहाँ दिखेंगे और आपकी स्वीकृति तक कुछ नहीं भेजा जाएगा।	اضبط وضع التقديم على «راسل مسؤولي التوظيف بعد موافقتي» في التشغيل والملف الشخصي. تظهر المسودات هنا ولا يُرسل شيء حتى توافق.
Open Run & profile	रन और प्रोफ़ाइल खोलें	فتح التشغيل والملف الشخصي
Subject	विषय	الموضوع
Message	संदेश	الرسالة
Approve and send	स्वीकृत करें और भेजें	وافق وأرسل
Confirm: send to this recruiter	पुष्टि करें: इस रिक्रूटर को भेजें	تأكيد: أرسل إلى مسؤول التوظيف هذا
Check the recipient and message, then confirm.	प्राप्तकर्ता और संदेश जाँचें, फिर पुष्टि करें।	تحقق من المستلم والرسالة ثم أكّد.
Reject	अस्वीकार करें	رفض
Waiting for approval	स्वीकृति की प्रतीक्षा	بانتظار الموافقة
Sending soon, undo available	जल्द भेजा जाएगा, पूर्ववत संभव	سيُرسل قريبًا، يمكن التراجع
Sending	भेजा जा रहा है	جارٍ الإرسال
Sent	भेजा गया	أُرسلت
Rejected	अस्वीकृत	مرفوضة
Failed	विफल	فشلت
Undone	पूर्ववत	تم التراجع
Approved. Sending after the undo window.	स्वीकृत। पूर्ववत करने का समय खत्म होने पर भेजा जाएगा।	تمت الموافقة. سيُرسل بعد انتهاء مهلة التراجع.
Rejected. This email will not be sent.	अस्वीकृत। यह ईमेल नहीं भेजा जाएगा।	مرفوضة. لن تُرسل هذه الرسالة.
Undone. The email is back in your queue.	पूर्ववत। ईमेल वापस आपकी कतार में है।	تم التراجع. عادت الرسالة إلى قائمتك.
Tailored resume	अनुकूलित रिज़्यूमे	سيرة ذاتية مخصصة
Your job search, run like a pipeline.	आपकी नौकरी की खोज, एक पाइपलाइन की तरह।	بحثك عن عمل، يُدار كخط إنتاج.
Sign in with an email OTP to access resume scoring, job discovery, recruiter draft templates, practice and daily run history.	रिज़्यूमे स्कोरिंग, नौकरी खोज, रिक्रूटर ड्राफ़्ट टेम्पलेट, अभ्यास और दैनिक रन इतिहास के लिए ईमेल OTP से साइन इन करें।	سجّل الدخول برمز OTP عبر البريد للوصول إلى تقييم السيرة واكتشاف الوظائف وقوالب الرسائل والتدريب وسجل التشغيل اليومي.
ATS score you can act on	ऐसा ATS स्कोर जिस पर आप काम कर सकें	درجة ATS يمكنك العمل عليها
See exactly which fixes raise it, then download a validated ATS-ready resume.	देखें कि कौन-से सुधार इसे बढ़ाते हैं, फिर सत्यापित ATS-तैयार रिज़्यूमे डाउनलोड करें।	اعرف بالضبط ما الذي يرفعها، ثم نزّل سيرة جاهزة لـ ATS وموثّقة.
Fresh, matched job leads	नई, मेल खाती जॉब लीड्स	فرص عمل جديدة ومطابقة
LinkedIn, Naukri and partner job boards, ranked against your skills and experience.	LinkedIn, Naukri और पार्टनर जॉब बोर्ड, आपके कौशल और अनुभव के आधार पर रैंक किए गए।	LinkedIn وNaukri ومواقع الوظائف الشريكة، مرتبة حسب مهاراتك وخبرتك.
Practice for the real job	असली नौकरी के लिए अभ्यास	تدرّب على الوظيفة الحقيقية
Job-specific mock tests, coding questions and interviews with daily and weekly reports.	जॉब के अनुसार मॉक टेस्ट, कोडिंग प्रश्न और इंटरव्यू, दैनिक और साप्ताहिक रिपोर्ट के साथ।	اختبارات تجريبية وأسئلة برمجة ومقابلات خاصة بالوظيفة مع تقارير يومية وأسبوعية.
Code	कोड	الرمز
Email OTP Sign In	ईमेल OTP से साइन इन	تسجيل الدخول برمز OTP
Enter your email and we will send a one-time sign-in code. No password needed.	अपना ईमेल दर्ज करें, हम एक बार इस्तेमाल होने वाला साइन-इन कोड भेजेंगे। पासवर्ड की ज़रूरत नहीं।	أدخل بريدك وسنرسل رمز دخول لمرة واحدة. لا حاجة لكلمة مرور.
Send OTP	OTP भेजें	إرسال الرمز
Send a new code	नया कोड भेजें	إرسال رمز جديد
6-digit code	6 अंकों का कोड	رمز من 6 أرقام
Verify and Continue	सत्यापित करें और जारी रखें	تحقق وتابع
Use a different email	दूसरा ईमेल इस्तेमाल करें	استخدم بريدًا آخر
New user? Verify your email first	नए उपयोगकर्ता? पहले अपना ईमेल सत्यापित करें	مستخدم جديد؟ تحقق من بريدك أولًا
Privacy notice	गोपनीयता सूचना	إشعار الخصوصية
Enter a valid email address like name@example.com.	name@example.com जैसा मान्य ईमेल पता दर्ज करें।	أدخل بريدًا إلكترونيًا صحيحًا مثل name@example.com.
Sending your code…	आपका कोड भेजा जा रहा है…	جارٍ إرسال الرمز…
Unable to send OTP.	OTP नहीं भेजा जा सका।	تعذّر إرسال الرمز.
Unable to reach the server. Check your connection and try again.	सर्वर से संपर्क नहीं हो सका। अपना कनेक्शन जाँचें और फिर कोशिश करें।	تعذّر الوصول إلى الخادم. تحقق من اتصالك وحاول مجددًا.
Unable to reach the server. Please try again.	सर्वर से संपर्क नहीं हो सका। कृपया फिर कोशिश करें।	تعذّر الوصول إلى الخادم. يرجى المحاولة مجددًا.
Verify your email	अपना ईमेल सत्यापित करें	تحقق من بريدك
Verify once, sign in with a code after.	एक बार सत्यापित करें, फिर कोड से साइन इन करें।	تحقق مرة واحدة، ثم سجّل الدخول برمز.
New users verify their email once through AWS SES. After verification, return to login and request your OTP normally.	नए उपयोगकर्ता AWS SES से एक बार अपना ईमेल सत्यापित करते हैं। सत्यापन के बाद लॉगिन पर लौटें और सामान्य रूप से OTP माँगें।	يتحقق المستخدمون الجدد من بريدهم مرة واحدة عبر AWS SES. بعد التحقق، عد إلى صفحة الدخول واطلب الرمز كالمعتاد.
New User Registration	नए उपयोगकर्ता का पंजीकरण	تسجيل مستخدم جديد
Enter your email address. AWS will send a verification email with a link that approves this address for sign-in codes.	अपना ईमेल पता दर्ज करें। AWS एक सत्यापन ईमेल भेजेगा जिसके लिंक से यह पता साइन-इन कोड के लिए स्वीकृत हो जाएगा।	أدخل بريدك الإلكتروني. سترسل AWS رسالة تحقق برابط يعتمد هذا العنوان لرموز الدخول.
Send Verification Link	सत्यापन लिंक भेजें	إرسال رابط التحقق
Requesting the AWS verification email…	AWS सत्यापन ईमेल का अनुरोध किया जा रहा है…	جارٍ طلب رسالة التحقق من AWS…
Unable to request verification right now.	अभी सत्यापन का अनुरोध नहीं हो सका।	تعذّر طلب التحقق الآن.
Verification email requested. Check your inbox.	सत्यापन ईमेल का अनुरोध हो गया। अपना इनबॉक्स देखें।	تم طلب رسالة التحقق. تفقد بريدك الوارد.
After clicking the AWS verification link, come back to the login page and click Send OTP.	AWS सत्यापन लिंक पर क्लिक करने के बाद लॉगिन पेज पर लौटें और OTP भेजें पर क्लिक करें।	بعد النقر على رابط التحقق من AWS، عد إلى صفحة الدخول وانقر إرسال الرمز.
Back to Login	लॉगिन पर वापस जाएँ	العودة إلى تسجيل الدخول
Daily and weekly trends for your mock tests and mock interviews, for all practice or one job.	आपके मॉक टेस्ट और मॉक इंटरव्यू के दैनिक और साप्ताहिक रुझान, सारे अभ्यास या एक जॉब के लिए।	الاتجاهات اليومية والأسبوعية لاختباراتك ومقابلاتك التجريبية، لكل التدريب أو لوظيفة واحدة.
Period	अवधि	الفترة
Daily (14 days)	दैनिक (14 दिन)	يومي (14 يومًا)
Weekly (8 weeks)	साप्ताहिक (8 सप्ताह)	أسبوعي (8 أسابيع)
Job	जॉब	الوظيفة
All practice	सारा अभ्यास	كل التدريب
Summary	सारांश	الملخص
What to do next	आगे क्या करें	ما الذي تفعله بعد ذلك
Mock Test scores	मॉक टेस्ट स्कोर	درجات الاختبار التجريبي
Attempts	प्रयास	المحاولات
Average score %	औसत स्कोर %	متوسط الدرجة %
Mock Interview scores	मॉक इंटरव्यू स्कोर	درجات المقابلة التجريبية
Sessions	सत्र	الجلسات
Average score	औसत स्कोर	متوسط الدرجة
Topic accuracy (Mock Test)	विषय सटीकता (मॉक टेस्ट)	دقة المواضيع (الاختبار التجريبي)
Interview skills	इंटरव्यू कौशल	مهارات المقابلة
By difficulty and coding	कठिनाई और कोडिंग के अनुसार	حسب الصعوبة والبرمجة
Interview question types	इंटरव्यू प्रश्नों के प्रकार	أنواع أسئلة المقابلة
Recent tests	हाल के टेस्ट	الاختبارات الأخيرة
Recent interviews	हाल के इंटरव्यू	المقابلات الأخيرة
Readiness index	तैयारी सूचकांक	مؤشر الجاهزية
Practice streak	अभ्यास की लगातार अवधि	سلسلة التدريب
Mock Test average	मॉक टेस्ट औसत	متوسط الاختبار التجريبي
Interview average	इंटरव्यू औसत	متوسط المقابلة
Completed	पूरे हुए	المكتملة
No earlier data to compare	तुलना के लिए पहले का डेटा नहीं	لا بيانات سابقة للمقارنة
No data yet.	अभी कोई डेटा नहीं।	لا بيانات بعد.
Score trend	स्कोर का रुझान	اتجاه الدرجة
Practise to see your readiness	अपनी तैयारी देखने के लिए अभ्यास करें	تدرّب لترى جاهزيتك
Interview ready	इंटरव्यू के लिए तैयार	جاهز للمقابلة
Getting there	लगभग पहुँच रहे हैं	تقترب من الهدف
Needs focused practice	केंद्रित अभ्यास की ज़रूरत	يحتاج إلى تدريب مركّز
Topic	विषय	الموضوع
Accuracy	सटीकता	الدقة
Code questions	कोड प्रश्न	أسئلة البرمجة
Complete a mock test to see topic accuracy.	विषय सटीकता देखने के लिए एक मॉक टेस्ट पूरा करें।	أكمل اختبارًا تجريبيًا لترى دقة المواضيع.
Complete a mock interview to see skill scores.	कौशल स्कोर देखने के लिए एक मॉक इंटरव्यू पूरा करें।	أكمل مقابلة تجريبية لترى درجات المهارات.
No graded questions yet.	अभी कोई ग्रेड किए गए प्रश्न नहीं।	لا أسئلة مصححة بعد.
No interview answers yet.	अभी कोई इंटरव्यू उत्तर नहीं।	لا إجابات مقابلة بعد.
No tests in this window.	इस अवधि में कोई टेस्ट नहीं।	لا اختبارات في هذه الفترة.
Start a mock test	मॉक टेस्ट शुरू करें	ابدأ اختبارًا تجريبيًا
No interviews in this window.	इस अवधि में कोई इंटरव्यू नहीं।	لا مقابلات في هذه الفترة.
Start a mock interview	मॉक इंटरव्यू शुरू करें	ابدأ مقابلة تجريبية
Score	स्कोर	الدرجة
Date	तारीख	التاريخ
Interview	इंटरव्यू	المقابلة
General practice	सामान्य अभ्यास	تدريب عام
Communication	संवाद	التواصل
Technical accuracy	तकनीकी सटीकता	الدقة التقنية
Confidence	विश्वास स्तर	الثقة
Problem solving	समस्या समाधान	حل المشكلات
easy	आसान	سهل
medium	मध्यम	متوسط
hard	कठिन	صعب
mixed	मिश्रित	مختلط
quick	त्वरित	سريع
standard	मानक	قياسي
full	पूर्ण	كامل
How we use your data	हम आपके डेटा का उपयोग कैसे करते हैं	كيف نستخدم بياناتك
We use your resume and profile only to score ATS readiness, find matching jobs, prepare tailored resumes and application drafts, and run practice tests and interviews for you. Recruiter emails are sent only after you approve each one. You can download or delete your data at any time.	हम आपके रिज़्यूमे और प्रोफ़ाइल का उपयोग केवल ATS तैयारी स्कोर करने, मेल खाती नौकरियाँ ढूँढने, अनुकूलित रिज़्यूमे और आवेदन ड्राफ़्ट तैयार करने, और आपके लिए अभ्यास टेस्ट व इंटरव्यू चलाने के लिए करते हैं। रिक्रूटर ईमेल हर एक की आपकी स्वीकृति के बाद ही भेजे जाते हैं। आप कभी भी अपना डेटा डाउनलोड या डिलीट कर सकते हैं।	نستخدم سيرتك الذاتية وملفك فقط لتقييم الجاهزية لـ ATS، والعثور على الوظائف المطابقة، وإعداد السير المخصصة ومسودات التقديم، وإجراء الاختبارات والمقابلات التدريبية لك. لا تُرسل رسائل مسؤولي التوظيف إلا بعد موافقتك على كل واحدة. ويمكنك تنزيل بياناتك أو حذفها في أي وقت.
What we store:	हम क्या संग्रहित करते हैं:	ما نخزّنه:
your resume file and text, profile (roles, skills, locations, links), job leads found for you, tailored resumes, mock test and interview answers and scores, and approval decisions.	आपकी रिज़्यूमे फ़ाइल और टेक्स्ट, प्रोफ़ाइल (भूमिकाएँ, कौशल, स्थान, लिंक), आपके लिए मिली जॉब लीड्स, अनुकूलित रिज़्यूमे, मॉक टेस्ट और इंटरव्यू के उत्तर और स्कोर, और स्वीकृति के निर्णय।	ملف سيرتك ونصها، والملف الشخصي (الأدوار والمهارات والمواقع والروابط)، وفرص العمل التي وُجدت لك، والسير المخصصة، وإجابات الاختبارات والمقابلات ودرجاتها، وقرارات الموافقة.
What we never use:	हम क्या कभी उपयोग नहीं करते:	ما لا نستخدمه أبدًا:
age, gender, religion, caste, marital status, photo or other personal attributes are not used for matching or scoring, and are removed before any review.	उम्र, लिंग, धर्म, जाति, वैवाहिक स्थिति, फ़ोटो या अन्य निजी विशेषताएँ मिलान या स्कोरिंग में उपयोग नहीं होतीं, और किसी भी समीक्षा से पहले हटा दी जाती हैं।	لا يُستخدم العمر أو الجنس أو الدين أو الطائفة أو الحالة الاجتماعية أو الصورة أو أي سمات شخصية أخرى في المطابقة أو التقييم، وتُحذف قبل أي مراجعة.
AI services:	AI सेवाएँ:	خدمات الذكاء الاصطناعي:
when enabled, parts of your resume or answers are sent to an AI provider for feedback, without storing them at the provider.	चालू होने पर, फ़ीडबैक के लिए आपके रिज़्यूमे या उत्तरों के हिस्से AI प्रदाता को भेजे जाते हैं, प्रदाता के पास संग्रहित किए बिना।	عند التفعيل، تُرسل أجزاء من سيرتك أو إجاباتك إلى مزوّد ذكاء اصطناعي للحصول على ملاحظات، دون تخزينها لدى المزوّد.
Retention:	संग्रहण अवधि:	الاحتفاظ:
the details you give when you start (name, mobile, and your course, batch, specialisation and CGPA, or your subject, department and experience) are seen only by Kairoz admins, to manage access and support you and your college.	शुरुआत में दी गई आपकी जानकारी (नाम, मोबाइल, और आपका कोर्स, बैच, विशेषज्ञता और CGPA, या आपका विषय, विभाग और अनुभव) केवल Kairoz एडमिन देखते हैं, एक्सेस संभालने और आपकी व आपके कॉलेज की मदद के लिए।	التفاصيل التي تقدمها عند البدء (الاسم والجوال، ومقررك ودفعتك وتخصصك ومعدلك التراكمي، أو مادتك وقسمك وخبرتك) لا يراها إلا مسؤولو Kairoz، لإدارة الوصول ودعمك ودعم كليتك.
Your rights:	आपके अधिकार:	حقوقك:
download or delete your data below at any time, or withdraw consent by deleting your account.	नीचे कभी भी अपना डेटा डाउनलोड या डिलीट करें, या अपना खाता डिलीट करके सहमति वापस लें।	نزّل بياناتك أو احذفها أدناه في أي وقت، أو اسحب موافقتك بحذف حسابك.
Your consent	आपकी सहमति	موافقتك
Accept the notice	सूचना स्वीकार करें	قبول الإشعار
Notice accepted.	सूचना स्वीकार की गई।	تم قبول الإشعار.
Download my data	मेरा डेटा डाउनलोड करें	تنزيل بياناتي
A JSON file with your profile, runs, job leads, tests, interviews, approval queue and activity log.	आपकी प्रोफ़ाइल, रन, जॉब लीड्स, टेस्ट, इंटरव्यू, स्वीकृति कतार और गतिविधि लॉग वाली एक JSON फ़ाइल।	ملف JSON يتضمن ملفك وعمليات التشغيل وفرص العمل والاختبارات والمقابلات وقائمة الموافقات وسجل النشاط.
Delete my account	मेरा खाता डिलीट करें	حذف حسابي
Permanently removes your resume, profile, runs, tailored resumes, tests, interviews, drafts and schedule. This cannot be undone.	आपका रिज़्यूमे, प्रोफ़ाइल, रन, अनुकूलित रिज़्यूमे, टेस्ट, इंटरव्यू, ड्राफ़्ट और शेड्यूल हमेशा के लिए हटा देता है। इसे पूर्ववत नहीं किया जा सकता।	يحذف نهائيًا سيرتك وملفك وعمليات التشغيل والسير المخصصة والاختبارات والمقابلات والمسودات والجدول. لا يمكن التراجع عن ذلك.
Type your email to confirm	पुष्टि के लिए अपना ईमेल लिखें	اكتب بريدك للتأكيد
Delete everything	सब कुछ डिलीट करें	حذف كل شيء
Deleting…	डिलीट हो रहा है…	جارٍ الحذف…
Your account and data were deleted. Redirecting…	आपका खाता और डेटा डिलीट हो गया। आगे भेजा जा रहा है…	تم حذف حسابك وبياناتك. جارٍ التحويل…
Activity log	गतिविधि लॉग	سجل النشاط
Consents, approvals, sent emails and data exports for your account.	आपके खाते की सहमतियाँ, स्वीकृतियाँ, भेजे गए ईमेल और डेटा एक्सपोर्ट।	الموافقات والاعتمادات والرسائل المرسلة وعمليات تصدير البيانات لحسابك.
No recorded actions yet.	अभी कोई दर्ज कार्रवाई नहीं।	لا إجراءات مسجلة بعد.
When	कब	متى
Action	कार्रवाई	الإجراء
Details	विवरण	التفاصيل
consent given	सहमति दी गई	تم منح الموافقة
approval queued	स्वीकृति के लिए कतार में	أُضيفت إلى قائمة الموافقة
approval approved	स्वीकृत	تمت الموافقة
approval undone	स्वीकृति पूर्ववत	تم التراجع عن الموافقة
approval rejected	अस्वीकृत	مرفوضة
approval sent	ईमेल भेजा गया	أُرسلت الرسالة
approval send failed	ईमेल भेजना विफल	فشل إرسال الرسالة
data exported	डेटा एक्सपोर्ट किया गया	تم تصدير البيانات
Window	अवधि	الفترة
Last 24 hours	पिछले 24 घंटे	آخر 24 ساعة
Last 7 days	पिछले 7 दिन	آخر 7 أيام
Last 30 days	पिछले 30 दिन	آخر 30 يومًا
Refresh	रीफ़्रेश करें	تحديث
Quality, coverage, human-in-the-loop, practice, operations, AI cost and business metrics. CloudWatch receives the same events as Embedded Metric Format logs.	गुणवत्ता, कवरेज, मानवीय निगरानी, अभ्यास, संचालन, AI लागत और व्यावसायिक मेट्रिक्स। CloudWatch को यही इवेंट Embedded Metric Format लॉग के रूप में मिलते हैं।	مقاييس الجودة والتغطية والإشراف البشري والتدريب والتشغيل وتكلفة الذكاء الاصطناعي والأعمال. يتلقى CloudWatch الأحداث نفسها كسجلات Embedded Metric Format.
Recommendation quality	सुझाव की गुणवत्ता	جودة التوصيات
Coverage	कवरेज	التغطية
Human in the loop	मानवीय निगरानी	الإشراف البشري
Mock tests and interviews	मॉक टेस्ट और इंटरव्यू	الاختبارات والمقابلات التجريبية
Operations	संचालन	التشغيل
AI usage and cost	AI उपयोग और लागत	استخدام الذكاء الاصطناعي وتكلفته
Business	व्यवसाय	الأعمال
No alerts in this window.	इस अवधि में कोई अलर्ट नहीं।	لا تنبيهات في هذه الفترة.
High:	उच्च:	مرتفع:
Medium:	मध्यम:	متوسط:
Mock Test · Job-Specific Assessment	मॉक टेस्ट · जॉब-विशेष मूल्यांकन	اختبار تجريبي · تقييم خاص بالوظيفة
Multiple-choice questions tailored to your job leads	आपकी जॉब लीड्स के अनुसार बहुविकल्पीय प्रश्न	أسئلة اختيار من متعدد مخصصة لفرص عملك
Set up your test	अपना टेस्ट सेट करें	أعدّ اختبارك
Pick a job lead and the test is built from its required skills, the skills you matched, and its Additional Skills, plus aptitude and reasoning questions used in screening rounds.	एक जॉब लीड चुनें; टेस्ट उसके ज़रूरी कौशल, आपके मेल खाते कौशल और उसके अतिरिक्त कौशल से बनता है, साथ में स्क्रीनिंग राउंड वाले एप्टीट्यूड और रीज़निंग प्रश्न भी।	اختر فرصة عمل ويُبنى الاختبار من مهاراتها المطلوبة والمهارات التي تطابقها ومهاراتها الإضافية، مع أسئلة قدرات واستدلال تُستخدم في جولات الفرز.
Job lead	जॉब लीड	فرصة العمل
Loading your job leads…	आपकी जॉब लीड्स लोड हो रही हैं…	جارٍ تحميل فرص عملك…
Test length	टेस्ट की लंबाई	طول الاختبار
Quick	त्वरित	سريع
Standard	मानक	قياسي
Full	पूर्ण	كامل
10 questions · ~13 min	10 प्रश्न · ~13 मिनट	10 أسئلة · ~13 دقيقة
20 questions · ~25 min	20 प्रश्न · ~25 मिनट	20 سؤالًا · ~25 دقيقة
30 questions · ~38 min	30 प्रश्न · ~38 मिनट	30 سؤالًا · ~38 دقيقة
Difficulty	कठिनाई	الصعوبة
Mixed - matched to your experience (recommended)	मिश्रित - आपके अनुभव के अनुसार (सुझाया गया)	مختلط - حسب خبرتك (موصى به)
Mostly easy	ज़्यादातर आसान	سهل في الغالب
Mostly medium	ज़्यादातर मध्यम	متوسط في الغالب
Mostly hard	ज़्यादातर कठिन	صعب في الغالب
Start Mock Test	मॉक टेस्ट शुरू करें	ابدأ الاختبار التجريبي
How it works	यह कैसे काम करता है	كيف يعمل
One correct answer per question; no negative marking.	हर प्रश्न का एक सही उत्तर; कोई नेगेटिव मार्किंग नहीं।	إجابة صحيحة واحدة لكل سؤال؛ بلا خصم للدرجات.
The timer runs on the server. The test auto-submits when time is up.	टाइमर सर्वर पर चलता है। समय खत्म होने पर टेस्ट अपने-आप सबमिट हो जाता है।	يعمل المؤقت على الخادم. يُسلَّم الاختبار تلقائيًا عند انتهاء الوقت.
Move between questions freely and mark any for review.	प्रश्नों के बीच आराम से जाएँ और किसी को भी समीक्षा के लिए चिह्नित करें।	تنقّل بين الأسئلة بحرية وعلّم أيًا منها للمراجعة.
Your answers are saved in this browser if the page reloads.	पेज दोबारा लोड होने पर भी आपके उत्तर इस ब्राउज़र में सेव रहते हैं।	تُحفظ إجاباتك في هذا المتصفح إذا أُعيد تحميل الصفحة.
Answers and explanations are shown only after you submit.	उत्तर और व्याख्या सबमिट करने के बाद ही दिखते हैं।	تظهر الإجابات والشروح بعد التسليم فقط.
Each retake prefers questions you have not seen before.	हर बार दोबारा देने पर नए प्रश्नों को प्राथमिकता मिलती है।	تفضّل كل إعادة الأسئلة التي لم ترها من قبل.
Technical jobs include code questions: predict the output, spot the bug, estimate complexity. Every code answer is verified by running it.	तकनीकी जॉब में कोड प्रश्न होते हैं: आउटपुट बताएँ, बग पकड़ें, जटिलता का अनुमान लगाएँ। हर कोड उत्तर को चलाकर सत्यापित किया गया है।	تتضمن الوظائف التقنية أسئلة برمجة: توقّع الناتج، اكتشف الخطأ، قدّر التعقيد. كل إجابة برمجية موثّقة بتشغيلها.
The difficulty mix you choose is applied exactly; your daily and weekly trends are in	आपका चुना कठिनाई मिश्रण ठीक वैसा ही लागू होता है; आपके दैनिक और साप्ताहिक रुझान यहाँ हैं:	يُطبَّق مزيج الصعوبة الذي تختاره بدقة؛ واتجاهاتك اليومية والأسبوعية في
No completed tests yet.	अभी कोई टेस्ट पूरा नहीं हुआ।	لا اختبارات مكتملة بعد.
Recent tests	हाल के टेस्ट	الاختبارات الأخيرة
Result	परिणाम	النتيجة
History is unavailable right now.	इतिहास अभी उपलब्ध नहीं है।	السجل غير متاح الآن.
Building your test…	आपका टेस्ट बन रहा है…	جارٍ إنشاء اختبارك…
Code for this question	इस प्रश्न का कोड	رمز هذا السؤال
← Previous	← पिछला	السابق →
Next →	अगला →	← التالي
Mark for review	समीक्षा के लिए चिह्नित करें	علّم للمراجعة
Unmark review	समीक्षा चिह्न हटाएँ	إلغاء علامة المراجعة
Clear answer	उत्तर साफ़ करें	مسح الإجابة
Questions	प्रश्न	الأسئلة
Answered	उत्तर दिए	تمت الإجابة
Not answered	उत्तर नहीं दिए	لم تتم الإجابة
Marked	चिह्नित	مُعلَّمة
Marked for review	समीक्षा के लिए चिह्नित	مُعلَّمة للمراجعة
Submit Test	टेस्ट सबमिट करें	تسليم الاختبار
Submitting…	सबमिट हो रहा है…	جارٍ التسليم…
Review & submit	देखें और सबमिट करें	راجع وسلّم
Time left	बचा समय	الوقت المتبقي
Time is up — submitting…	समय खत्म — सबमिट हो रहा है…	انتهى الوقت — جارٍ التسليم…
Shortcuts: 1–4 or A–D to answer · ← → to move · M to mark	शॉर्टकट: उत्तर के लिए 1–4 या A–D · आगे-पीछे के लिए ← → · चिह्नित करने के लिए M	الاختصارات: 1–4 أو A–D للإجابة · ← → للتنقل · M للتعليم
Scorecard	स्कोरकार्ड	بطاقة النتائج
Topic breakdown	विषयवार विवरण	تفصيل المواضيع
Difficulty breakdown	कठिनाईवार विवरण	تفصيل الصعوبة
Focus next	अगला फ़ोकस	ركّز بعد ذلك
Answer review	उत्तरों की समीक्षा	مراجعة الإجابات
All	सभी	الكل
Incorrect	गलत	خاطئة
Unanswered	बिना उत्तर	بلا إجابة
Correct	सही	صحيحة
Retake with new questions	नए प्रश्नों के साथ दोबारा दें	أعد الاختبار بأسئلة جديدة
Choose another job	दूसरी जॉब चुनें	اختر وظيفة أخرى
Practise the interview	इंटरव्यू का अभ्यास करें	تدرّب على المقابلة
Back to Dashboard	डैशबोर्ड पर वापस जाएँ	العودة إلى لوحة التحكم
Excellent	उत्कृष्ट	ممتاز
Good	अच्छा	جيد
Average	औसत	متوسط
Needs improvement	सुधार की ज़रूरत	يحتاج إلى تحسين
Ready to apply	आवेदन के लिए तैयार	جاهز للتقديم
Almost ready	लगभग तैयार	جاهز تقريبًا
Prepare before applying	आवेदन से पहले तैयारी करें	استعد قبل التقديم
Time used	लगा समय	الوقت المستغرق
No topic below 50%. Keep practising the lowest bars above.	कोई विषय 50% से नीचे नहीं। ऊपर के सबसे छोटे बार वाले विषयों का अभ्यास जारी रखें।	لا موضوع أقل من 50%. واصل التدرب على أقصر الأشرطة أعلاه.
This attempt was submitted after the time limit. Practise pacing: about one minute per question.	यह प्रयास समय सीमा के बाद सबमिट हुआ। गति का अभ्यास करें: हर प्रश्न पर लगभग एक मिनट।	سُلّمت هذه المحاولة بعد انتهاء الوقت. تدرّب على الإيقاع: نحو دقيقة لكل سؤال.
Report a problem with this question	इस प्रश्न में समस्या बताएँ	أبلغ عن مشكلة في هذا السؤال
Reported - thank you. A reviewer will check this question.	रिपोर्ट हो गया - धन्यवाद। एक समीक्षक इस प्रश्न की जाँच करेगा।	تم الإبلاغ - شكرًا. سيراجع أحد المراجعين هذا السؤال.
Please sign in again.	कृपया फिर से साइन इन करें।	يرجى تسجيل الدخول مجددًا.
General practice (from your profile)	सामान्य अभ्यास (आपकी प्रोफ़ाइल से)	تدريب عام (من ملفك)
Run the agent from the dashboard to get job-specific tests.	जॉब-विशेष टेस्ट के लिए डैशबोर्ड से एजेंट चलाएँ।	شغّل الوكيل من لوحة التحكم للحصول على اختبارات خاصة بالوظيفة.
Topics are chosen from the job title and description.	विषय जॉब के पद और विवरण से चुने जाते हैं।	تُختار المواضيع من المسمى والوصف الوظيفي.
Mock Interview Agent · Virtual Interview Studio	मॉक इंटरव्यू एजेंट · वर्चुअल इंटरव्यू स्टूडियो	وكيل المقابلة التجريبية · استوديو المقابلات الافتراضي
Elapsed	बीता समय	المنقضي
Progress	प्रगति	التقدم
Voice	आवाज़	الصوت
Interview Setup	इंटरव्यू सेटअप	إعداد المقابلة
Pick a job lead to practise for that exact role, then choose accent, length, and camera.	उसी भूमिका के अभ्यास के लिए एक जॉब लीड चुनें, फिर लहजा, लंबाई और कैमरा चुनें।	اختر فرصة عمل للتدرب على ذلك الدور تحديدًا، ثم اختر اللهجة والطول والكاميرا.
General practice (profile roles)	सामान्य अभ्यास (प्रोफ़ाइल की भूमिकाएँ)	تدريب عام (أدوار الملف)
Interviewer accent	इंटरव्यूअर का लहजा	لهجة المحاور
Indian English	भारतीय अंग्रेज़ी	الإنجليزية الهندية
American English	अमेरिकी अंग्रेज़ी	الإنجليزية الأمريكية
British English	ब्रिटिश अंग्रेज़ी	الإنجليزية البريطانية
Australian English	ऑस्ट्रेलियाई अंग्रेज़ी	الإنجليزية الأسترالية
Canadian English	कनाडाई अंग्रेज़ी	الإنجليزية الكندية
Singapore English	सिंगापुरी अंग्रेज़ी	الإنجليزية السنغافورية
Preview voice	आवाज़ सुनें	معاينة الصوت
Checking regional voices...	क्षेत्रीय आवाज़ें जाँची जा रही हैं...	جارٍ فحص الأصوات الإقليمية...
Interview length	इंटरव्यू की लंबाई	طول المقابلة
Standard - 8 balanced questions	मानक - 8 संतुलित प्रश्न	قياسي - 8 أسئلة متوازنة
Quick confidence round - 5 foundation questions	त्वरित आत्मविश्वास राउंड - 5 बुनियादी प्रश्न	جولة ثقة سريعة - 5 أسئلة أساسية
Deep practice - 10 advanced questions	गहन अभ्यास - 10 उन्नत प्रश्न	تدريب معمّق - 10 أسئلة متقدمة
Enable Camera	कैमरा चालू करें	تشغيل الكاميرا
Turn Camera Off	कैमरा बंद करें	إيقاف الكاميرا
Start Interview	इंटरव्यू शुरू करें	ابدأ المقابلة
End	समाप्त करें	إنهاء
Current Question	मौजूदा प्रश्न	السؤال الحالي
Ready	तैयार	جاهز
Start the interview to receive the first role-specific question.	भूमिका-विशेष पहला प्रश्न पाने के लिए इंटरव्यू शुरू करें।	ابدأ المقابلة لتتلقى أول سؤال خاص بالدور.
Tip: answer with situation, technical action, tradeoff, and measurable result.	सुझाव: स्थिति, तकनीकी कदम, ट्रेड-ऑफ़ और मापने योग्य परिणाम के साथ उत्तर दें।	نصيحة: أجب بالموقف والإجراء التقني والموازنة والنتيجة القابلة للقياس.
AI interviewer avatar	AI इंटरव्यूअर अवतार	صورة المحاور الآلي
AI Interviewer - Sarah	AI इंटरव्यूअर - सारा	المحاورة الآلية - سارة
Ready to begin a professional mock interview.	एक प्रोफ़ेशनल मॉक इंटरव्यू शुरू करने के लिए तैयार।	جاهزة لبدء مقابلة تجريبية احترافية.
Replay	फिर से सुनें	إعادة التشغيل
Record	रिकॉर्ड करें	تسجيل
Stop	रोकें	إيقاف
Camera preview appears here after permission is granted.	अनुमति मिलने के बाद कैमरा प्रीव्यू यहाँ दिखेगा।	تظهر معاينة الكاميرا هنا بعد منح الإذن.
Camera preview is not available in this browser. Interview can continue without video.	इस ब्राउज़र में कैमरा प्रीव्यू उपलब्ध नहीं है। इंटरव्यू बिना वीडियो के जारी रह सकता है।	معاينة الكاميرا غير متاحة في هذا المتصفح. يمكن متابعة المقابلة بدون فيديو.
Camera permission was not granted. Interview can continue without video.	कैमरा की अनुमति नहीं मिली। इंटरव्यू बिना वीडियो के जारी रह सकता है।	لم يُمنح إذن الكاميرا. يمكن متابعة المقابلة بدون فيديو.
Your video	आपका वीडियो	الفيديو الخاص بك
Your Answer	आपका उत्तर	إجابتك
Code Answer	कोड उत्तर	إجابة برمجية
Idle	निष्क्रिय	خامل
Editor	एडिटर	المحرر
Response transcript	उत्तर का ट्रांसक्रिप्ट	نص الإجابة
Speak after clicking Record, or type your answer here. Use examples, technical depth, and measurable impact.	रिकॉर्ड पर क्लिक करके बोलें, या अपना उत्तर यहाँ लिखें। उदाहरण, तकनीकी गहराई और मापने योग्य प्रभाव बताएँ।	تحدث بعد النقر على تسجيل، أو اكتب إجابتك هنا. استخدم أمثلة وعمقًا تقنيًا وأثرًا قابلًا للقياس.
Code response	कोड उत्तर	إجابة برمجية
Coding problems: press Run sample tests to check your code. It runs only in your browser, never on our server.	कोडिंग समस्याएँ: अपना कोड जाँचने के लिए सैंपल टेस्ट चलाएँ दबाएँ। यह केवल आपके ब्राउज़र में चलता है, हमारे सर्वर पर कभी नहीं।	مسائل البرمجة: اضغط تشغيل الاختبارات النموذجية لفحص الرمز. يعمل في متصفحك فقط، ولا يعمل على خادمنا أبدًا.
Other / Plain text	अन्य / सादा टेक्स्ट	أخرى / نص عادي
Code response editor	कोड उत्तर एडिटर	محرر الإجابة البرمجية
Write your solution here...	अपना समाधान यहाँ लिखें...	اكتب حلك هنا...
Submit & Next	सबमिट करें और आगे बढ़ें	سلّم وانتقل للتالي
Clear	साफ़ करें	مسح
Interview Transcript	इंटरव्यू ट्रांसक्रिप्ट	نص المقابلة
Resume templates	रिज़्यूमे टेम्पलेट	قوالب السيرة الذاتية
Every template is a single text column with standard headings and no tables, icons or photos, so applicant tracking systems read it correctly. Each one is checked after it is built.	हर टेम्पलेट एक ही कॉलम का टेक्स्ट है, जिसमें मानक शीर्षक हैं और कोई तालिका, आइकन या फ़ोटो नहीं, ताकि एप्लिकेंट ट्रैकिंग सिस्टम उसे सही पढ़ सकें। बनने के बाद हर एक की जाँच की जाती है।	كل قالب عمود نصي واحد بعناوين قياسية وبلا جداول أو أيقونات أو صور، لتقرأه أنظمة تتبّع المتقدمين بشكل صحيح. ويُفحص كل قالب بعد إنشائه.
Recommended	सुझाया गया	موصى به
Your main resume	आपका मुख्य रिज़्यूमे	سيرتك الرئيسية
ATS check passed	ATS जाँच पास	اجتاز فحص ATS
Used for tailored resumes	अनुकूलित रिज़्यूमे के लिए उपयोग	مستخدم للسير المخصصة
Use for tailored resumes	अनुकूलित रिज़्यूमे के लिए उपयोग करें	استخدمه للسير المخصصة
Build in this template	इस टेम्पलेट में बनाएँ	أنشئ بهذا القالب
Building this template…	यह टेम्पलेट बन रहा है…	جارٍ إنشاء هذا القالب…
Retry this template	यह टेम्पलेट फिर से आज़माएँ	أعد محاولة هذا القالب
Resume template	रिज़्यूमे टेम्पलेट	قالب السيرة الذاتية
Page 1 of your resume in this template	इस टेम्पलेट में आपके रिज़्यूमे का पहला पेज	الصفحة الأولى من سيرتك بهذا القالب
Prepare this template first.	पहले यह टेम्पलेट तैयार करें।	أعدّ هذا القالب أولًا.
Unknown resume template.	अज्ञात रिज़्यूमे टेम्पलेट।	قالب سيرة ذاتية غير معروف.
Preview is not available.	प्रीव्यू उपलब्ध नहीं है।	المعاينة غير متاحة.
Classic Professional	क्लासिक प्रोफ़ेशनल	احترافي كلاسيكي
Modern Clean	मॉडर्न क्लीन	حديث وبسيط
Technical	टेक्निकल	تقني
Fresher / Graduate	फ्रेशर / ग्रेजुएट	حديث التخرج
Executive	एग्ज़ीक्यूटिव	تنفيذي
Most roles and industries	ज़्यादातर भूमिकाएँ और उद्योग	معظم الأدوار والقطاعات
Product, design, marketing and business roles	प्रोडक्ट, डिज़ाइन, मार्केटिंग और बिज़नेस भूमिकाएँ	أدوار المنتج والتصميم والتسويق والأعمال
Software, data, AI, cloud and engineering roles	सॉफ़्टवेयर, डेटा, AI, क्लाउड और इंजीनियरिंग भूमिकाएँ	أدوار البرمجيات والبيانات والذكاء الاصطناعي والسحابة والهندسة
Students, freshers and up to 2 years of experience	छात्र, फ्रेशर और 2 वर्ष तक का अनुभव	الطلاب وحديثو التخرج وحتى سنتين من الخبرة
Senior, lead and management roles (8+ years)	वरिष्ठ, लीड और प्रबंधन भूमिकाएँ (8+ वर्ष)	الأدوار العليا والقيادية والإدارية (8+ سنوات)
Centred name, navy section headings with a thin rule. The safest choice for any ATS.	बीच में नाम, पतली रेखा के साथ नेवी रंग के शीर्षक। किसी भी ATS के लिए सबसे सुरक्षित विकल्प।	اسم في المنتصف وعناوين أقسام كحلية بخط رفيع. الخيار الأكثر أمانًا لأي نظام ATS.
Left-aligned name with a teal accent line and title-case headings. Contemporary but plain text.	बाईं ओर नाम, टील रंग की रेखा और सामान्य केस में शीर्षक। आधुनिक, फिर भी सादा टेक्स्ट।	اسم محاذٍ لليسار مع خط بلون أزرق مخضر وعناوين بأحرف استهلالية. عصري لكنه نص عادي.
Skills and projects first, compact spacing, dark slate accents. Puts your stack where recruiters look.	पहले कौशल और प्रोजेक्ट, कसी हुई जगह, गहरे स्लेटी रंग। आपकी तकनीकें वहीं जहाँ रिक्रूटर देखते हैं।	المهارات والمشاريع أولًا، بتباعد مضغوط ولمسات رمادية داكنة. يضع تقنياتك حيث ينظر مسؤولو التوظيف.
Education, skills and projects before experience, so your strongest evidence comes first.	अनुभव से पहले शिक्षा, कौशल और प्रोजेक्ट, ताकि आपका सबसे मज़बूत प्रमाण पहले दिखे।	التعليم والمهارات والمشاريع قبل الخبرة، لتظهر أقوى أدلتك أولًا.
Serif typography, black headings and generous spacing; leadership and achievements up front.	सेरिफ़ फ़ॉन्ट, काले शीर्षक और खुली जगह; नेतृत्व और उपलब्धियाँ सबसे आगे।	خط مذيّل وعناوين سوداء وتباعد واسع؛ القيادة والإنجازات في المقدمة.
You have under 2 years of experience, so education, skills and projects lead the page.	आपका अनुभव 2 वर्ष से कम है, इसलिए शिक्षा, कौशल और प्रोजेक्ट पेज पर सबसे पहले हैं।	خبرتك أقل من سنتين، لذا يتصدر التعليم والمهارات والمشاريع الصفحة.
With 8+ years of experience, a senior layout puts leadership and achievements first.	8+ वर्ष के अनुभव के साथ, वरिष्ठ लेआउट नेतृत्व और उपलब्धियाँ पहले रखता है।	مع خبرة 8+ سنوات، يضع التخطيط القيادي القيادة والإنجازات أولًا.
A classic layout is the safest choice for this role and parses in every ATS.	इस भूमिका के लिए क्लासिक लेआउट सबसे सुरक्षित है और हर ATS में सही पढ़ा जाता है।	التخطيط الكلاسيكي هو الخيار الأكثر أمانًا لهذا الدور ويُقرأ في كل أنظمة ATS.
Recommendation from Kairoz	Kairoz की सिफ़ारिश	توصية من Kairoz
Based on your mock tests, mock interviews, the ATS check of your resume, the skills for your target roles and your job leads.	आपके मॉक टेस्ट, मॉक इंटरव्यू, रिज़्यूमे की ATS जाँच, लक्षित भूमिकाओं के कौशल और जॉब लीड्स के आधार पर।	بناءً على اختباراتك ومقابلاتك التجريبية وفحص ATS لسيرتك ومهارات أدوارك المستهدفة وفرص العمل.
Gaps	कमियाँ	الفجوات
Next steps	अगले कदम	الخطوات التالية
Priority	प्राथमिकता	الأولوية
Area	क्षेत्र	المجال
Gap	कमी	الفجوة
What we saw	हमने क्या देखा	ما لاحظناه
Medium	मध्यम	متوسطة
Why:	क्यों:	السبب:
Skills for target roles	लक्षित भूमिकाओं के कौशल	مهارات الأدوار المستهدفة
Resume templates	रिज़्यूमे टेम्पलेट	قوالب السيرة الذاتية
No gaps found. Your resume, job leads and practice scores look strong.	कोई कमी नहीं मिली। आपका रिज़्यूमे, जॉब लीड्स और अभ्यास स्कोर मज़बूत दिखते हैं।	لم تُعثر على فجوات. تبدو سيرتك وفرص عملك ونتائج تدريبك قوية.
Recommendations are not available right now.	सिफ़ारिशें अभी उपलब्ध नहीं हैं।	التوصيات غير متاحة الآن.
No gaps found in your latest resume check, job leads or practice.	आपकी पिछली रिज़्यूमे जाँच, जॉब लीड्स या अभ्यास में कोई कमी नहीं मिली।	لم تُعثر على فجوات في آخر فحص لسيرتك أو فرص عملك أو تدريبك.
Your resume has not been checked yet	आपके रिज़्यूमे की अभी जाँच नहीं हुई है	لم تُفحص سيرتك الذاتية بعد
ATS score is below the 80 most screening systems pass comfortably	ATS स्कोर 80 से कम है, जिसे ज़्यादातर स्क्रीनिंग सिस्टम आसानी से पास करते हैं	درجة ATS أقل من 80 التي تجتازها معظم أنظمة الفرز بسهولة
Keywords for your target roles are missing from your resume	आपके रिज़्यूमे में लक्षित भूमिकाओं के कीवर्ड नहीं हैं	الكلمات المفتاحية لأدوارك المستهدفة غير موجودة في سيرتك
Your resume may be filtered out by the job description's screening rules	जॉब विवरण के स्क्रीनिंग नियम आपके रिज़्यूमे को छाँट सकते हैं	قد تستبعد قواعد الفرز في الوصف الوظيفي سيرتك
Parts of your resume are hard for an ATS to read	आपके रिज़्यूमे के कुछ हिस्से ATS के लिए पढ़ना मुश्किल है	يصعب على ATS قراءة أجزاء من سيرتك
None of your job leads is a strong match yet	अभी आपकी कोई जॉब लीड मज़बूत मिलान नहीं है	لا توجد فرصة عمل مطابقة بقوة بعد
Most leads do not state the experience they need	ज़्यादातर लीड्स ज़रूरी अनुभव नहीं बतातीं	معظم الفرص لا تذكر الخبرة المطلوبة
No mock test taken yet	अभी कोई मॉक टेस्ट नहीं दिया	لم تُجرِ أي اختبار تجريبي بعد
Weak topics in your mock tests	आपके मॉक टेस्ट के कमज़ोर विषय	مواضيع ضعيفة في اختباراتك التجريبية
Hard questions are a weak spot	कठिन प्रश्न आपकी कमज़ोरी हैं	الأسئلة الصعبة نقطة ضعف
Code-reading questions need work	कोड पढ़ने वाले प्रश्नों पर काम चाहिए	أسئلة قراءة الرمز تحتاج إلى تحسين
Mock test scores are below the level for applying	मॉक टेस्ट स्कोर आवेदन के स्तर से नीचे हैं	درجات الاختبار التجريبي أقل من مستوى التقديم
No mock interview completed yet	अभी कोई मॉक इंटरव्यू पूरा नहीं हुआ	لم تُكمل أي مقابلة تجريبية بعد
Some question types score low	कुछ प्रकार के प्रश्नों में स्कोर कम है	بعض أنواع الأسئلة تحصل على درجات منخفضة
Coding answers in interviews need work	इंटरव्यू में कोडिंग उत्तरों पर काम चाहिए	إجابات البرمجة في المقابلات تحتاج إلى تحسين
Upload your resume and run the agent to get your ATS score and job leads.	ATS स्कोर और जॉब लीड्स पाने के लिए रिज़्यूमे अपलोड करें और एजेंट चलाएँ।	ارفع سيرتك وشغّل الوكيل للحصول على درجة ATS وفرص العمل.
Follow the resume improvements, then run the agent again.	रिज़्यूमे सुधार लागू करें, फिर एजेंट दोबारा चलाएँ।	طبّق تحسينات السيرة، ثم شغّل الوكيل مجددًا.
Add the missing keywords you genuinely have to your skills and experience bullets; never add ones you cannot show.	जो छूटे कीवर्ड आपके पास सच में हैं, उन्हें कौशल और अनुभव में जोड़ें; जिन्हें साबित न कर सकें, उन्हें कभी न जोड़ें।	أضف الكلمات المفتاحية الناقصة التي تملكها فعلًا إلى المهارات ونقاط الخبرة؛ ولا تضف أبدًا ما لا يمكنك إثباته.
Close the listed screening risks in your resume, or target roles whose requirements you meet.	रिज़्यूमे में बताए गए स्क्रीनिंग जोखिम दूर करें, या ऐसी भूमिकाएँ चुनें जिनकी शर्तें आप पूरी करते हैं।	عالج مخاطر الفرز المذكورة في سيرتك، أو استهدف أدوارًا تستوفي متطلباتها.
Download your resume in an ATS template from Resume & ATS and use that file to apply.	रिज़्यूमे और ATS से किसी ATS टेम्पलेट में रिज़्यूमे डाउनलोड करें और उसी फ़ाइल से आवेदन करें।	نزّل سيرتك بقالب ATS من قسم السيرة الذاتية وATS واستخدم ذلك الملف للتقديم.
Broaden your target roles or locations (or add Remote), then run the agent again.	लक्षित भूमिकाएँ या स्थान बढ़ाएँ (या Remote जोड़ें), फिर एजेंट दोबारा चलाएँ।	وسّع الأدوار أو المواقع المستهدفة (أو أضف العمل عن بُعد)، ثم شغّل الوكيل مجددًا.
Add the skills you already have to your profile and paste a target job description, then run again.	जो कौशल आपके पास हैं उन्हें प्रोफ़ाइल में जोड़ें और लक्षित जॉब विवरण पेस्ट करें, फिर दोबारा चलाएँ।	أضف المهارات التي تملكها إلى ملفك والصق وصفًا وظيفيًا مستهدفًا، ثم شغّل مجددًا.
Open those postings and confirm the experience level before applying.	आवेदन से पहले उन पोस्टिंग को खोलकर अनुभव स्तर की पुष्टि करें।	افتح تلك الإعلانات وتأكد من مستوى الخبرة قبل التقديم.
Take a Quick mock test on your top job lead to find your weak topics.	कमज़ोर विषय जानने के लिए अपनी सबसे अच्छी जॉब लीड पर त्वरित मॉक टेस्ट दें।	خذ اختبارًا تجريبيًا سريعًا على أفضل فرصة عمل لديك لتعرف مواضيعك الضعيفة.
Practise multi-step and code-reading problems under time; choose 'Mostly hard' once a week.	समय सीमा में बहु-चरणीय और कोड पढ़ने वाली समस्याओं का अभ्यास करें; हफ़्ते में एक बार 'ज़्यादातर कठिन' चुनें।	تدرّب على المسائل متعددة الخطوات وقراءة الرمز ضمن وقت محدد؛ واختر «صعب في الغالب» مرة أسبوعيًا.
Trace short snippets by hand (loops, indexes, mutation) before checking the answer.	उत्तर देखने से पहले छोटे कोड को हाथ से ट्रेस करें (लूप, इंडेक्स, बदलाव)।	تتبّع المقاطع القصيرة يدويًا (الحلقات والفهارس والتعديل) قبل التحقق من الإجابة.
Review the explanations of your last test, then retake it with new questions.	पिछले टेस्ट की व्याख्याएँ देखें, फिर नए प्रश्नों के साथ दोबारा दें।	راجع شروح اختبارك الأخير، ثم أعده بأسئلة جديدة.
Complete one mock interview to get scores for communication, accuracy, confidence and problem solving.	संवाद, सटीकता, आत्मविश्वास और समस्या समाधान के स्कोर पाने के लिए एक मॉक इंटरव्यू पूरा करें।	أكمل مقابلة تجريبية واحدة لتحصل على درجات التواصل والدقة والثقة وحل المشكلات.
Run the sample tests, handle empty input and state time and space complexity in a comment.	सैंपल टेस्ट चलाएँ, खाली इनपुट सँभालें और कमेंट में समय व स्थान जटिलता बताएँ।	شغّل الاختبارات النموذجية، وتعامل مع المدخلات الفارغة، واذكر تعقيد الوقت والمساحة في تعليق.
Keep your edge: retake a mock test on your top job lead and aim to beat your best score.	अपनी बढ़त बनाए रखें: सबसे अच्छी जॉब लीड पर मॉक टेस्ट दोबारा दें और अपना सबसे अच्छा स्कोर पार करें।	حافظ على تفوقك: أعد اختبارًا تجريبيًا على أفضل فرصة عمل لديك واسعَ لتجاوز أفضل درجاتك.
Answer in 60-90 seconds with one example and a clear result.	60-90 सेकंड में एक उदाहरण और स्पष्ट परिणाम के साथ उत्तर दें।	أجب في 60-90 ثانية بمثال واحد ونتيجة واضحة.
State the concept, the trade-off you chose and how you validated it.	अवधारणा, चुना गया ट्रेड-ऑफ़ और उसकी जाँच का तरीका बताएँ।	اذكر المفهوم والموازنة التي اخترتها وكيف تحققت منها.
Lead with your decision and your own role ("I built...").	अपने निर्णय और अपनी भूमिका से शुरू करें ("मैंने बनाया...")।	ابدأ بقرارك ودورك أنت ("أنا بنيت...").
Use clarify, options, decision, test, outcome.	स्पष्ट करें, विकल्प, निर्णय, परीक्षण, परिणाम का क्रम अपनाएँ।	اتبع: التوضيح، الخيارات، القرار، الاختبار، النتيجة.
Practise this skill in your next mock interview.	अगले मॉक इंटरव्यू में इस कौशल का अभ्यास करें।	تدرّب على هذه المهارة في مقابلتك التجريبية القادمة.
Narrow your target roles to the titles you want, then run the agent again.	लक्षित भूमिकाओं को अपनी पसंद के पदों तक सीमित करें, फिर एजेंट दोबारा चलाएँ।	ضيّق أدوارك المستهدفة إلى المسميات التي تريدها، ثم شغّل الوكيل مجددًا.
Update your locations (add Remote if you accept it), then run again.	अपने स्थान अपडेट करें (Remote स्वीकार हो तो जोड़ें), फिर दोबारा चलाएँ।	حدّث مواقعك (وأضف العمل عن بُعد إن كنت تقبله)، ثم شغّل مجددًا.
Check that your years of experience on Run & profile are correct.	रन और प्रोफ़ाइल में अपने अनुभव के वर्ष सही हैं, यह जाँचें।	تأكد من صحة سنوات خبرتك في التشغيل والملف الشخصي.
List your strongest skills first on Run & profile so matching uses them.	रन और प्रोफ़ाइल में सबसे मज़बूत कौशल पहले लिखें ताकि मिलान में उनका उपयोग हो।	اكتب أقوى مهاراتك أولًا في التشغيل والملف الشخصي لتعتمد عليها المطابقة.
Refine your target roles, skills and locations, then run again.	लक्षित भूमिकाएँ, कौशल और स्थान बेहतर करें, फिर दोबारा चलाएँ।	حسّن أدوارك ومهاراتك ومواقعك المستهدفة، ثم شغّل مجددًا.
wrong role	गलत भूमिका	دور غير مناسب
wrong location	गलत स्थान	موقع غير مناسب
wrong seniority	गलत वरिष्ठता स्तर	مستوى أقدمية غير مناسب
skills do not match	कौशल मेल नहीं खाते	المهارات غير متطابقة
other reasons	अन्य कारण	أسباب أخرى
high	उच्च	مرتفعة
low	कम	منخفضة
your target roles	आपकी लक्षित भूमिकाओं	أدوارك المستهدفة
No agent run found	कोई एजेंट रन नहीं मिला	لم يُعثر على أي تشغيل للوكيل
0 leads found	0 लीड्स मिलीं	لم تُعثر على فرص
What we saw:	हमने क्या देखा:	ما لاحظناه:
No answers captured yet.	अभी कोई उत्तर दर्ज नहीं हुआ।	لم تُسجَّل أي إجابات بعد.
User specific	उपयोगकर्ता-विशेष	خاص بالمستخدم
Logical Reasoning	तार्किक क्षमता	الاستدلال المنطقي
Quantitative Aptitude	मात्रात्मक योग्यता	القدرات الكمية
Verbal Ability	मौखिक क्षमता	القدرة اللفظية
No code submitted.	कोई कोड सबमिट नहीं हुआ।	لم يُسلَّم أي رمز.
No answer captured.	कोई उत्तर दर्ज नहीं हुआ।	لم تُسجَّل أي إجابة.
Unable to load interview context.	इंटरव्यू संदर्भ लोड नहीं हो सका।	تعذّر تحميل سياق المقابلة.
Entry level (0-2 years)	एंट्री लेवल (0-2 वर्ष)	مستوى مبتدئ (0-2 سنة)
Mid level (2-5 years)	मध्य स्तर (2-5 वर्ष)	مستوى متوسط (2-5 سنوات)
Senior (5+ years)	वरिष्ठ (5+ वर्ष)	خبير (5+ سنوات)
- Add target roles and skills on the dashboard.	- डैशबोर्ड पर लक्षित भूमिकाएँ और कौशल जोड़ें।	- أضف الأدوار المستهدفة والمهارات في لوحة التحكم.
Recent Interviews	हाल के इंटरव्यू	المقابلات الأخيرة
Unable to start interview.	इंटरव्यू शुरू नहीं हो सका।	تعذّر بدء المقابلة.
Unable to start interview. Please retry.	इंटरव्यू शुरू नहीं हो सका। कृपया फिर कोशिश करें।	تعذّر بدء المقابلة. يرجى المحاولة مجددًا.
Listening · pause-safe	सुन रहा है · रुकने पर भी सुरक्षित	يستمع · آمن عند التوقف
Speech recognition is not available in this browser. Type your answer and continue.	इस ब्राउज़र में स्पीच रिकग्निशन उपलब्ध नहीं है। अपना उत्तर लिखें और आगे बढ़ें।	التعرف على الكلام غير متاح في هذا المتصفح. اكتب إجابتك وتابع.
Interview completed. Building your performance scorecard.	इंटरव्यू पूरा हुआ। आपका प्रदर्शन स्कोरकार्ड बन रहा है।	اكتملت المقابلة. جارٍ إعداد بطاقة أدائك.
Unable to save interview.	इंटरव्यू सेव नहीं हो सका।	تعذّر حفظ المقابلة.
AI-assisted evaluation	AI-सहायता प्राप्त मूल्यांकन	تقييم بمساعدة الذكاء الاصطناعي
Evidence-based evaluation	प्रमाण-आधारित मूल्यांकन	تقييم قائم على الأدلة
Practice:	अभ्यास:	التدريب:
Target:	लक्ष्य:	الهدف:
Weaknesses	कमज़ोरियाँ	نقاط الضعف
Improvement areas	सुधार के क्षेत्र	مجالات التحسين
Performance dimensions	प्रदर्शन के आयाम	أبعاد الأداء
Preparation plan for your next interview	आपके अगले इंटरव्यू की तैयारी योजना	خطة التحضير لمقابلتك القادمة
See how your scores change day by day and week by week in	देखें कि आपके स्कोर दिन-ब-दिन और हफ़्ते-दर-हफ़्ते कैसे बदलते हैं:	اطّلع على تغيّر درجاتك يومًا بيوم وأسبوعًا بأسبوع في
Scorecard ready. Review your transcript and practice again when ready.	स्कोरकार्ड तैयार है। अपना ट्रांसक्रिप्ट देखें और तैयार होने पर फिर अभ्यास करें।	بطاقة النتائج جاهزة. راجع النص وتدرّب مجددًا عندما تكون مستعدًا.
Unable to load regional voices.	क्षेत्रीय आवाज़ें लोड नहीं हो सकीं।	تعذّر تحميل الأصوات الإقليمية.
Regional voice preview unavailable. Please retry.	क्षेत्रीय आवाज़ का प्रीव्यू उपलब्ध नहीं। कृपया फिर कोशिश करें।	معاينة الصوت الإقليمي غير متاحة. يرجى المحاولة مجددًا.
No matching regional female voice is installed.	कोई मेल खाती क्षेत्रीय महिला आवाज़ इंस्टॉल नहीं है।	لا يوجد صوت أنثوي إقليمي مطابق مثبّت.
Neural speech was unavailable; trying an installed browser voice.	न्यूरल स्पीच उपलब्ध नहीं थी; ब्राउज़र में इंस्टॉल आवाज़ आज़माई जा रही है।	الكلام العصبي غير متاح؛ تجربة صوت مثبّت في المتصفح.
Run sample tests	सैंपल टेस्ट चलाएँ	تشغيل الاختبارات النموذجية
Reset starter code	शुरुआती कोड रीसेट करें	إعادة الرمز الأولي
Example	उदाहरण	مثال
Input:	इनपुट:	المدخل:
Output:	आउटपुट:	المخرج:
Why:	क्यों:	السبب:
Write your solution, press "Run sample tests", then Submit.	अपना समाधान लिखें, "सैंपल टेस्ट चलाएँ" दबाएँ, फिर सबमिट करें।	اكتب حلك، واضغط "تشغيل الاختبارات النموذجية"، ثم سلّم.
This language is reviewed without running. Explain your approach in comments.	यह भाषा चलाए बिना जाँची जाती है। कमेंट में अपना तरीका समझाएँ।	تُراجع هذه اللغة دون تشغيل. اشرح طريقتك في التعليقات.
Tests run for Python, JavaScript and SQL only	टेस्ट केवल Python, JavaScript और SQL के लिए चलते हैं	تعمل الاختبارات لـ Python وJavaScript وSQL فقط
Starting Python (first run downloads about 10 MB)...	Python शुरू हो रहा है (पहली बार लगभग 10 MB डाउनलोड होगा)...	جارٍ تشغيل Python (يُنزّل أول تشغيل نحو 10 ميغابايت)...
Running tests...	टेस्ट चल रहे हैं...	جارٍ تشغيل الاختبارات...
Tests are not available for this language.	इस भाषा के लिए टेस्ट उपलब्ध नहीं हैं।	الاختبارات غير متاحة لهذه اللغة.
Could not run:	चला नहीं सका:	تعذّر التشغيل:
Query result matches	क्वेरी परिणाम मेल खाता है	نتيجة الاستعلام مطابقة
Query result differs: got	क्वेरी परिणाम अलग है: मिला	نتيجة الاستعلام مختلفة: الناتج
Sample tests (run in your browser):	सैंपल टेस्ट (आपके ब्राउज़र में चलते हैं):	الاختبارات النموذجية (تعمل في متصفحك):
Your code	आपका कोड	الرمز الخاص بك
One model solution	एक आदर्श समाधान	حل نموذجي
Was this feedback useful?	क्या यह फ़ीडबैक उपयोगी था?	هل كانت هذه الملاحظات مفيدة؟
Rate the feedback from 1 to 5	फ़ीडबैक को 1 से 5 तक रेट करें	قيّم الملاحظات من 1 إلى 5
The score or feedback seems unfair	स्कोर या फ़ीडबैक अनुचित लगता है	الدرجة أو الملاحظات تبدو غير عادلة
Thanks - your rating helps us improve the evaluator.	धन्यवाद - आपकी रेटिंग से मूल्यांकन बेहतर होता है।	شكرًا - تقييمك يساعدنا على تحسين المقيّم.
Could not save your rating.	आपकी रेटिंग सेव नहीं हो सकी।	تعذّر حفظ تقييمك.
This problem has no runnable entry point.	इस समस्या में चलाने योग्य शुरुआती फ़ंक्शन नहीं है।	لا تحتوي هذه المسألة على نقطة دخول قابلة للتشغيل.
Time limit exceeded. Check for an infinite loop or a very slow approach.	समय सीमा पार हो गई। अनंत लूप या बहुत धीमा तरीका तो नहीं, जाँचें।	تم تجاوز الحد الزمني. تحقق من وجود حلقة لا نهائية أو طريقة بطيئة جدًا.
The runner could not start. Check your internet connection.	रनर शुरू नहीं हो सका। अपना इंटरनेट कनेक्शन जाँचें।	تعذّر بدء المشغّل. تحقق من اتصالك بالإنترنت.
Certifications	सर्टिफ़िकेशन	الشهادات
Target role skills	लक्षित भूमिका के कौशल	مهارات الدور المستهدف
Resume content	रिज़्यूमे की सामग्री	محتوى السيرة الذاتية
Your resume has no Projects section	आपके रिज़्यूमे में प्रोजेक्ट्स सेक्शन नहीं है	لا يوجد قسم للمشاريع في سيرتك
Add a Projects section with 2-3 projects (tools used and a measurable result for each).	2-3 प्रोजेक्ट्स के साथ प्रोजेक्ट्स सेक्शन जोड़ें (हर एक के लिए इस्तेमाल किए टूल और मापने योग्य परिणाम)।	أضف قسمًا للمشاريع فيه 2-3 مشاريع (الأدوات المستخدمة ونتيجة قابلة للقياس لكل منها).
Your resume has no Certifications section	आपके रिज़्यूमे में सर्टिफ़िकेशन सेक्शन नहीं है	لا يوجد قسم للشهادات في سيرتك
Skills on your profile that your resume does not mention	आपकी प्रोफ़ाइल के कौशल जिनका रिज़्यूमे में ज़िक्र नहीं है	مهارات في ملفك لا تذكرها سيرتك
Skills your job leads ask for that your Skills section leaves out	जॉब लीड्स जो कौशल माँगती हैं पर आपके कौशल सेक्शन में नहीं हैं	مهارات تطلبها فرص العمل ولا يذكرها قسم المهارات لديك
Your resume has no summary at the top	आपके रिज़्यूमे में ऊपर सारांश नहीं है	لا يوجد ملخص في أعلى سيرتك
No Summary or Profile section found	सारांश या प्रोफ़ाइल सेक्शन नहीं मिला	لم يُعثر على قسم الملخص أو النبذة
Few resume bullets show a measurable result	रिज़्यूमे के कम बिंदुओं में मापने योग्य परिणाम है	قليل من نقاط سيرتك يُظهر نتيجة قابلة للقياس
Rewrite your top three bullets as action, tool and result, with a real number (time saved, users, accuracy or cost).	अपने शीर्ष तीन बिंदुओं को कदम, टूल और परिणाम के रूप में असली संख्या के साथ दोबारा लिखें (बचा समय, उपयोगकर्ता, सटीकता या लागत)।	أعد كتابة أهم ثلاث نقاط بصيغة الإجراء والأداة والنتيجة، مع رقم حقيقي (الوقت الموفَّر أو المستخدمون أو الدقة أو التكلفة).
Where these leads came from	ये लीड्स कहाँ से आईं	مصادر هذه الفرص
No postings for your roles	आपकी भूमिकाओं के लिए कोई पोस्टिंग नहीं	لا توجد إعلانات لأدوارك
Did not answer this time	इस बार जवाब नहीं मिला	لم يستجب هذه المرة
Too slow; skipped this run	बहुत धीमा; इस रन में छोड़ा गया	بطيء جدًا؛ تم تخطيه في هذا التشغيل
a small web service with a REST API, a database and tests, deployed online with its code on GitHub	REST API, डेटाबेस और टेस्ट वाली एक छोटी वेब सेवा, ऑनलाइन डिप्लॉय और उसका कोड GitHub पर	خدمة ويب صغيرة بواجهة REST API وقاعدة بيانات واختبارات، منشورة على الإنترنت وشيفرتها على GitHub
an end-to-end pipeline that loads a public dataset into a warehouse on a schedule, with data-quality checks	एक एंड-टू-एंड पाइपलाइन जो किसी सार्वजनिक डेटासेट को शेड्यूल पर वेयरहाउस में लोड करे, डेटा-गुणवत्ता जाँच के साथ	خط بيانات متكامل يحمّل مجموعة بيانات عامة إلى مستودع بيانات وفق جدول، مع فحوص لجودة البيانات
a dashboard on a public dataset that answers three business questions, with a short write-up of the findings	किसी सार्वजनिक डेटासेट पर एक डैशबोर्ड जो तीन व्यावसायिक सवालों के जवाब दे, निष्कर्षों के छोटे विवरण के साथ	لوحة معلومات على مجموعة بيانات عامة تجيب عن ثلاثة أسئلة عمل، مع ملخص قصير للنتائج
a model trained on a public dataset, evaluated with a clear metric and served behind a small API	किसी सार्वजनिक डेटासेट पर ट्रेन किया मॉडल, स्पष्ट मीट्रिक से जाँचा गया और एक छोटे API से उपलब्ध	نموذج مدرَّب على مجموعة بيانات عامة، مُقيَّم بمقياس واضح ومتاح عبر واجهة API صغيرة
a containerised app deployed to the cloud with Terraform, a CI/CD pipeline and basic monitoring	Terraform, CI/CD पाइपलाइन और बुनियादी मॉनिटरिंग के साथ क्लाउड पर डिप्लॉय किया गया कंटेनर ऐप	تطبيق في حاوية منشور على السحابة باستخدام Terraform وخط CI/CD ومراقبة أساسية
a written case study of one product or project: the problem, the plan, delivery and the measured result	किसी एक प्रोडक्ट या प्रोजेक्ट का लिखित केस स्टडी: समस्या, योजना, डिलीवरी और मापा गया परिणाम	دراسة حالة مكتوبة لمنتج أو مشروع واحد: المشكلة والخطة والتنفيذ والنتيجة المقاسة
a valuation model and a one-page investment note on a listed company	किसी लिस्टेड कंपनी पर एक वैल्यूएशन मॉडल और एक पेज का निवेश नोट	نموذج تقييم ومذكرة استثمار من صفحة واحدة عن شركة مدرجة
a sample lesson plan with learning outcomes, an activity and an assessment	सीखने के परिणाम, एक गतिविधि और एक आकलन वाली नमूना पाठ योजना	خطة درس نموذجية بنواتج تعلّم ونشاط وتقييم
a short write-up of one hiring or onboarding improvement, with time-to-hire or retention numbers	किसी एक भर्ती या ऑनबोर्डिंग सुधार का छोटा विवरण, भर्ती समय या रिटेंशन के आँकड़ों के साथ	ملخص قصير لتحسين واحد في التوظيف أو التهيئة، مع أرقام مدة التوظيف أو الاحتفاظ
a campaign plan or sales pipeline report with targets, channels and results	लक्ष्य, चैनल और परिणाम वाली एक कैंपेन योजना या सेल्स पाइपलाइन रिपोर्ट	خطة حملة أو تقرير مسار مبيعات بالأهداف والقنوات والنتائج
a short case log of the procedures and patient outcomes you can discuss in an interview	उन प्रक्रियाओं और मरीज़ों के परिणामों का छोटा केस लॉग जिन पर आप इंटरव्यू में बात कर सकें	سجل حالات قصير للإجراءات ونتائج المرضى التي يمكنك مناقشتها في المقابلة
a process-improvement write-up showing the before and after cost, time or error rate	प्रक्रिया-सुधार का विवरण जो पहले और बाद की लागत, समय या त्रुटि दर दिखाए	ملخص لتحسين عملية يبيّن التكلفة أو الوقت أو معدل الخطأ قبل التحسين وبعده
two writing samples: a contract review memo and a research note on a recent judgment	दो लेखन नमूने: एक कॉन्ट्रैक्ट समीक्षा मेमो और किसी हाल के फ़ैसले पर शोध नोट	عيّنتا كتابة: مذكرة مراجعة عقد ومذكرة بحثية عن حكم حديث
two portfolio case studies that show the brief, your process and the outcome	दो पोर्टफ़ोलियो केस स्टडी जो ब्रीफ़, आपकी प्रक्रिया और परिणाम दिखाएँ	دراستا حالة في ملف الأعمال تعرضان المطلوب وطريقة عملك والنتيجة
a worked month-end close or reconciliation example you can walk an interviewer through	महीने के अंत की क्लोज़िंग या रिकंसिलिएशन का एक उदाहरण जिसे आप इंटरव्यू में समझा सकें	مثال عملي لإقفال نهاية الشهر أو تسوية حسابات يمكنك شرحه للمقابِل
a short summary of the volume you handled and the CSAT or resolution-time results you achieved	आपके संभाले गए वॉल्यूम और हासिल किए गए CSAT या समाधान-समय परिणामों का छोटा सारांश	ملخص قصير لحجم العمل الذي تعاملت معه ونتائج رضا العملاء أو وقت الحل التي حققتها
a design or process-improvement project with drawings and measured results	ड्रॉइंग और मापे गए परिणामों वाला एक डिज़ाइन या प्रक्रिया-सुधार प्रोजेक्ट	مشروع تصميم أو تحسين عملية مع رسومات ونتائج مقاسة
by Kairoz Corporation	Kairoz Corporation द्वारा	من Kairoz Corporation
Job Hunting Agent home	जॉब हंटिंग एजेंट होम	الصفحة الرئيسية لوكيل البحث عن عمل
your details	अपना विवरण	بياناتك
Your details	आपका विवरण	بياناتك
Full name	पूरा नाम	الاسم الكامل
Your name	आपका नाम	اسمك
Save	सहेजें	حفظ
Not now	अभी नहीं	ليس الآن
Shown on your dashboard. It stays the same whichever resume you upload.	आपके डैशबोर्ड पर दिखता है। आप कोई भी रिज़्यूमे अपलोड करें, यह वही रहता है।	يظهر في لوحة التحكم، ويبقى كما هو أيًّا كانت السيرة الذاتية التي ترفعها.
Enter your name.	अपना नाम दर्ज करें।	أدخل اسمك.
Enter your full name.	अपना पूरा नाम दर्ज करें।	أدخل اسمك الكامل.
Could not save your name.	आपका नाम सहेजा नहीं जा सका।	تعذّر حفظ اسمك.
Name saved.	नाम सहेजा गया।	تم حفظ الاسم.
Job search	नौकरी खोज	البحث عن وظيفة
Selected target roles	चुनी गई लक्षित भूमिकाएँ	الأدوار المستهدفة المختارة
Search roles, for example Data Analyst	भूमिकाएँ खोजें, जैसे Data Analyst	ابحث عن دور، مثل Data Analyst
Show role suggestions	भूमिका सुझाव दिखाएँ	عرض اقتراحات الأدوار
Role suggestions	भूमिका सुझाव	اقتراحات الأدوار
Selected locations	चुने गए स्थान	المواقع المختارة
Search a city, state or country	शहर, राज्य या देश खोजें	ابحث عن مدينة أو ولاية أو دولة
Show location suggestions	स्थान सुझाव दिखाएँ	عرض اقتراحات المواقع
Location suggestions	स्थान सुझाव	اقتراحات المواقع
Popular roles	लोकप्रिय भूमिकाएँ	أدوار شائعة
Popular locations	लोकप्रिय स्थान	مواقع شائعة
From your resume	आपके रिज़्यूमे से	من سيرتك الذاتية
Add another role	एक और भूमिका जोड़ें	أضف دورًا آخر
Add another location	एक और स्थान जोड़ें	أضف موقعًا آخر
Role limit reached	भूमिका सीमा पूरी हुई	تم بلوغ الحد الأقصى للأدوار
Location limit reached	स्थान सीमा पूरी हुई	تم بلوغ الحد الأقصى للمواقع
Choose your job locations.	अपनी नौकरी के स्थान चुनें।	اختر مواقع العمل.
Up to 8	अधिकतम 8	حتى 8
Cities, states, Anywhere in India, Remote or abroad	शहर, राज्य, भारत में कहीं भी, रिमोट या विदेश	مدن أو ولايات أو أي مكان في الهند أو عن بُعد أو خارج الهند
Anywhere in India	भारत में कहीं भी	أي مكان في الهند
Remote	रिमोट	عن بُعد
Comma separated	कॉमा से अलग करें	افصل بينها بفواصل
0 for freshers	फ्रेशर्स के लिए 0	0 للخريجين الجدد
Jobs per source	प्रति स्रोत नौकरियाँ	الوظائف لكل مصدر
Jobs per source must be from 1 to 50	प्रति स्रोत नौकरियाँ 1 से 50 के बीच होनी चाहिए	يجب أن يكون عدد الوظائف لكل مصدر من 1 إلى 50
Paste a job description	नौकरी का विवरण चिपकाएँ	الصق وصف الوظيفة
Optional. Paste a posting to check your resume against it.	वैकल्पिक। अपने रिज़्यूमे को जाँचने के लिए कोई पोस्टिंग चिपकाएँ।	اختياري. الصق إعلان وظيفة لمقارنة سيرتك الذاتية به.
Daily run	दैनिक रन	التشغيل اليومي
Time (IST)	समय (IST)	الوقت (IST)
Needed only to schedule	केवल शेड्यूल करने के लिए ज़रूरी	مطلوب للجدولة فقط
Schedule daily run	दैनिक रन शेड्यूल करें	جدولة التشغيل اليومي
Stop daily run	दैनिक रन रोकें	إيقاف التشغيل اليومي
IST (Asia/Kolkata)	IST (एशिया/कोलकाता)	IST (آسيا/كولكاتا)
In Email mode, each recruiter email waits in Approvals until you approve it.	ईमेल मोड में हर रिक्रूटर ईमेल आपकी स्वीकृति तक स्वीकृतियों में रुकता है।	في وضع البريد الإلكتروني، تنتظر كل رسالة لمسؤول التوظيف في الموافقات حتى توافق عليها.
Run once now, or schedule a daily run.	अभी एक बार चलाएँ, या दैनिक रन शेड्यूल करें।	شغّل مرة الآن، أو جدول تشغيلًا يوميًا.
PDF, DOCX or TXT, up to 10 MB	PDF, DOCX या TXT, 10 MB तक	PDF أو DOCX أو TXT، حتى 10 ميغابايت
No resume saved yet.	अभी कोई रिज़्यूमे सहेजा नहीं गया।	لا توجد سيرة ذاتية محفوظة بعد.
Upload resume	रिज़्यूमे अपलोड करें	ارفع السيرة الذاتية
Fill from resume	रिज़्यूमे से भरें	املأ من السيرة الذاتية
I'll type them	मैं खुद लिखूँगा	سأكتبها بنفسي
Reading your resume…	आपका रिज़्यूमे पढ़ा जा रहा है…	جارٍ قراءة سيرتك الذاتية…
Filled from your resume. Check the details before you run.	आपके रिज़्यूमे से भरा गया। रन से पहले विवरण जाँच लें।	تم الملء من سيرتك الذاتية. راجع البيانات قبل التشغيل.
Filled from your resume. Your resume does not show:	आपके रिज़्यूमे से भरा गया। आपके रिज़्यूमे में यह नहीं है:	تم الملء من سيرتك الذاتية. لا تتضمن سيرتك الذاتية:
. Please add it below.	. कृपया इसे नीचे जोड़ें।	. يُرجى إضافته أدناه.
. Please add them below.	. कृपया इन्हें नीचे जोड़ें।	. يُرجى إضافتها أدناه.
Enter your details in the form below.	नीचे दिए फ़ॉर्म में अपना विवरण भरें।	أدخل بياناتك في النموذج أدناه.
Upload your resume to see your ATS score and matched jobs.	अपना ATS स्कोर और मेल खाती नौकरियाँ देखने के लिए रिज़्यूमे अपलोड करें।	ارفع سيرتك الذاتية لترى درجة ATS والوظائف المطابقة.
Matched by role, skills, location and experience.	भूमिका, कौशल, स्थान और अनुभव से मिलान।	مطابقة حسب الدور والمهارات والموقع والخبرة.
Your ATS score, what to fix first, and an ATS-ready resume to download.	आपका ATS स्कोर, पहले क्या सुधारें, और डाउनलोड के लिए ATS-तैयार रिज़्यूमे।	درجة ATS، وما يجب إصلاحه أولًا، وسيرة ذاتية جاهزة لـ ATS للتنزيل.
Reusable draft message	दोबारा उपयोग योग्य ड्राफ़्ट संदेश	رسالة مسودة قابلة لإعادة الاستخدام
active	सक्रिय	نشطة
Mock test	मॉक टेस्ट	اختبار تجريبي
Mock interview	मॉक इंटरव्यू	مقابلة تجريبية
Create your account	अपना खाता बनाएँ	أنشئ حسابك
Create account	खाता बनाएँ	إنشاء حساب
Send verification link	सत्यापन लिंक भेजें	إرسال رابط التحقق
Back to sign in	साइन इन पर वापस जाएँ	العودة إلى تسجيل الدخول
Sending verification link…	सत्यापन लिंक भेजा जा रहा है…	جارٍ إرسال رابط التحقق…
Find jobs that fit your resume.	अपने रिज़्यूमे के अनुरूप नौकरियाँ खोजें।	ابحث عن وظائف تناسب سيرتك الذاتية.
Score your resume, see matched openings and practise for the interview.	अपने रिज़्यूमे का स्कोर देखें, मेल खाती नौकरियाँ देखें और इंटरव्यू का अभ्यास करें।	قيّم سيرتك الذاتية، واطّلع على الوظائف المطابقة، وتدرّب على المقابلة.
Confirm your email once. After that, you sign in with a code.	एक बार अपना ईमेल पुष्टि करें। उसके बाद आप कोड से साइन इन करेंगे।	أكّد بريدك الإلكتروني مرة واحدة، وبعدها تسجّل الدخول برمز.
We'll email you a 6-digit code.	हम आपको 6 अंकों का कोड ईमेल करेंगे।	سنرسل إليك رمزًا من 6 أرقام بالبريد الإلكتروني.
Send code	कोड भेजें	إرسال الرمز
New here? Create an account	नए हैं? खाता बनाएँ	جديد هنا؟ أنشئ حسابًا
Resume score	रिज़्यूमे स्कोर	درجة السيرة الذاتية
The ATS score, and the fixes that raise it.	ATS स्कोर, और उसे बढ़ाने वाले सुधार।	درجة ATS، والتعديلات التي ترفعها.
Matched jobs	मेल खाती नौकरियाँ	وظائف مطابقة
Openings from LinkedIn, Naukri and other boards that fit your skills and experience.	LinkedIn, Naukri और अन्य बोर्ड की नौकरियाँ जो आपके कौशल और अनुभव से मेल खाती हैं।	وظائف من LinkedIn وNaukri ومواقع أخرى تناسب مهاراتك وخبرتك.
Interview practice	इंटरव्यू अभ्यास	التدرّب على المقابلات
Mock tests and interviews for the roles you apply to.	जिन भूमिकाओं के लिए आप आवेदन करते हैं, उनके मॉक टेस्ट और इंटरव्यू।	اختبارات ومقابلات تجريبية للأدوار التي تتقدم إليها.
Create an account first, open the link in the verification email, then request your sign-in code here.	पहले खाता बनाएँ, सत्यापन ईमेल का लिंक खोलें, फिर यहाँ साइन-इन कोड माँगें।	أنشئ حسابًا أولًا، وافتح الرابط في رسالة التحقق، ثم اطلب رمز تسجيل الدخول هنا.
Public listing	सार्वजनिक लिस्टिंग	إعلان عام
Verified listing	सत्यापित लिस्टिंग	إعلان موثّق
We use your resume and profile only to score ATS readiness, find matching jobs, prepare tailored resumes and application drafts, and run practice tests and interviews for you. Recruiter emails are sent only after you approve each one. Proctored practice uses your camera and microphone locally and stores monitoring events and warnings, not video or audio. You can download or delete your data at any time.	हम आपके रिज़्यूमे और प्रोफ़ाइल का उपयोग केवल ATS तैयारी का स्कोर देने, मेल खाती नौकरियाँ खोजने, अनुकूलित रिज़्यूमे और आवेदन ड्राफ़्ट बनाने, और आपके लिए अभ्यास टेस्ट और इंटरव्यू चलाने के लिए करते हैं। रिक्रूटर ईमेल हर एक की आपकी स्वीकृति के बाद ही भेजे जाते हैं। निगरानी वाला अभ्यास कैमरा और माइक्रोफ़ोन का स्थानीय उपयोग करता है और निगरानी घटनाएँ और चेतावनियाँ सहेजता है, वीडियो या ऑडियो नहीं। आप कभी भी अपना डेटा डाउनलोड या हटा सकते हैं।	نستخدم سيرتك الذاتية وملفك فقط لتقييم جاهزيتك لـ ATS، والعثور على الوظائف المطابقة، وإعداد سير ذاتية مخصصة ومسودات طلبات، وإجراء اختبارات ومقابلات تدريبية لك. لا تُرسل رسائل مسؤولي التوظيف إلا بعد موافقتك على كل واحدة. يستخدم التدريب المراقَب الكاميرا والميكروفون محليًا ويحفظ أحداث المراقبة والتحذيرات، لا الفيديو أو الصوت. يمكنك تنزيل بياناتك أو حذفها في أي وقت.
Check Camera & Microphone	कैमरा और माइक्रोफ़ोन जाँचें	تحقق من الكاميرا والميكروفون
Check your camera and microphone before starting.	शुरू करने से पहले अपना कैमरा और माइक्रोफ़ोन जाँचें।	تحقق من الكاميرا والميكروفون قبل البدء.
Camera and microphone checks are required before starting.	शुरू करने से पहले कैमरा और माइक्रोफ़ोन की जाँच ज़रूरी है।	يجب التحقق من الكاميرا والميكروفون قبل البدء.
The test submits automatically when time is up.	समय पूरा होने पर टेस्ट अपने-आप जमा हो जाता है।	يُرسَل الاختبار تلقائيًا عند انتهاء الوقت.
No completed interviews yet.	अभी कोई पूरा इंटरव्यू नहीं।	لا توجد مقابلات مكتملة بعد.
Schedule Daily Run saves this resume and runs the agent every day at this time in your browser's timezone. Schedules survive server restarts.	दैनिक रन शेड्यूल करने पर यह रिज़्यूमे सेव होता है और एजेंट हर दिन इस समय आपके ब्राउज़र के टाइमज़ोन में चलता है। सर्वर रीस्टार्ट होने पर भी शेड्यूल बना रहता है।	تحفظ جدولة التشغيل اليومي هذه السيرة الذاتية وتشغّل الوكيل كل يوم في هذا الوقت حسب المنطقة الزمنية لمتصفحك. وتبقى الجداول بعد إعادة تشغيل الخادم.
With under 2 years of experience, postings that do not state the experience they need are hidden unless the job board itself filtered by experience, so you only see jobs at your level.	2 साल से कम अनुभव पर, जो पोस्टिंग ज़रूरी अनुभव नहीं बतातीं वे छिपी रहती हैं, जब तक जॉब बोर्ड ने खुद अनुभव से फ़िल्टर न किया हो, ताकि आपको सिर्फ़ आपके स्तर की जॉब दिखें।	مع خبرة أقل من سنتين، تُخفى الإعلانات التي لا تذكر الخبرة المطلوبة ما لم يكن موقع الوظائف نفسه قد صفّاها حسب الخبرة، لترى الوظائف المناسبة لمستواك فقط.
Answered, but no postings matched your roles	जवाब मिला, पर कोई पोस्टिंग आपकी भूमिकाओं से मेल नहीं खाई	استجاب، لكن لا توجد إعلانات تطابق أدوارك
Limiting requests from your network for now	फ़िलहाल आपके नेटवर्क से अनुरोध सीमित कर रहा है	يحدّ من الطلبات القادمة من شبكتك حاليًا
Blocked automated search this time	इस बार स्वचालित खोज रोक दी गई	حظر البحث الآلي هذه المرة
API key not accepted; check the key and your plan	API की स्वीकार नहीं हुई; की और अपना प्लान जाँचें	لم يُقبل مفتاح API؛ تحقق من المفتاح وخطتك
Could not connect; check your internet, VPN or firewall	कनेक्ट नहीं हो सका; अपना इंटरनेट, VPN या फ़ायरवॉल जाँचें	تعذّر الاتصال؛ تحقق من الإنترنت أو VPN أو جدار الحماية
Failed with an error on our side	हमारी तरफ़ की त्रुटि से विफल	فشل بسبب خطأ من جهتنا
Not searched in this run	इस रन में खोजा नहीं गया	لم يُبحث فيه في هذا التشغيل
The job sites could not be reached in this run	इस रन में जॉब साइटों तक पहुँच नहीं हो सकी	تعذّر الوصول إلى مواقع الوظائف في هذا التشغيل
Some job sites did not answer in this run	इस रन में कुछ जॉब साइटों ने जवाब नहीं दिया	لم تستجب بعض مواقع الوظائف في هذا التشغيل
None of the job sources answered, so this is not about your profile or resume. Check your internet connection, VPN or firewall, then run again.	किसी भी जॉब स्रोत ने जवाब नहीं दिया, इसलिए यह आपकी प्रोफ़ाइल या रिज़्यूमे की वजह से नहीं है। अपना इंटरनेट कनेक्शन, VPN या फ़ायरवॉल जाँचें, फिर दोबारा चलाएँ।	لم يستجب أي مصدر للوظائف، لذا فالأمر لا يتعلق بملفك أو سيرتك. تحقق من اتصال الإنترنت أو VPN أو جدار الحماية، ثم شغّل مجددًا.
The sources that answered had no postings at your level for these roles and locations, and the others did not answer. See Where these leads came from, then run again in a few minutes.	जिन स्रोतों ने जवाब दिया उनमें इन भूमिकाओं और स्थानों के लिए आपके स्तर की कोई पोस्टिंग नहीं थी, और बाकी ने जवाब नहीं दिया। ये लीड्स कहाँ से आईं देखें, फिर कुछ मिनट बाद दोबारा चलाएँ।	المصادر التي استجابت لم تكن لديها إعلانات بمستواك لهذه الأدوار والمواقع، ولم تستجب المصادر الأخرى. راجع مصادر هذه الفرص، ثم شغّل مجددًا بعد بضع دقائق.
Your latest run found no leads because the job sites did not answer.	आपके पिछले रन में कोई लीड नहीं मिली क्योंकि जॉब साइटों ने जवाब नहीं दिया।	لم يجد آخر تشغيل أي فرص لأن مواقع الوظائف لم تستجب.
Back to latest run	नवीनतम रन पर वापस	العودة إلى آخر تشغيل
Could not load that run.	वह रन लोड नहीं हो सका।	تعذّر تحميل ذلك التشغيل.
Company career pages	कंपनी करियर पेज	صفحات الوظائف لدى الشركات
Not used for these locations	इन स्थानों के लिए उपयोग नहीं होता	لا يُستخدم لهذه المواقع
Open the same search on Naukri, Indeed, Foundit and WorkIndia.	वही खोज Naukri, Indeed, Foundit और WorkIndia पर खोलें।	افتح البحث نفسه على Naukri وIndeed وFoundit وWorkIndia.
listings load only in a browser	लिस्टिंग केवल ब्राउज़र में खुलती हैं	لا تظهر الإعلانات إلا في المتصفح
lists jobs in Europe	यूरोप की नौकरियाँ दिखाता है	يعرض وظائف في أوروبا
With up to 2 years of experience, a posting that does not state the experience it needs is shown only when it is clearly entry-level, so you only see jobs at your level.	अधिकतम 2 वर्ष के अनुभव पर, जो पोस्टिंग ज़रूरी अनुभव नहीं बताती वह तभी दिखती है जब वह साफ़ तौर पर एंट्री-लेवल हो, ताकि आपको केवल आपके स्तर की नौकरियाँ दिखें।	مع خبرة حتى سنتين، لا يظهر الإعلان الذي لا يذكر الخبرة المطلوبة إلا إذا كان واضحًا أنه لمستوى المبتدئين، لترى الوظائف المناسبة لمستواك فقط.
Add your name	अपना नाम जोड़ें	أضف اسمك
Job area	जॉब क्षेत्र	مجال العمل
Choose a job area	जॉब क्षेत्र चुनें	اختر مجال العمل
Your job area	आपका जॉब क्षेत्र	مجال عملك
Consulting	कंसल्टिंग	الاستشارات
Secondary Research	सेकेंडरी रिसर्च	البحث الثانوي
Analytics	एनालिटिक्स	التحليلات
Marketing	मार्केटिंग	التسويق
Finance	फ़ाइनेंस	المالية
Human Resources	मानव संसाधन	الموارد البشرية
Sales & Business Development	सेल्स और बिज़नेस डेवलपमेंट	المبيعات وتطوير الأعمال
Product Management	प्रोडक्ट मैनेजमेंट	إدارة المنتجات
Software & IT	सॉफ़्टवेयर और IT	البرمجيات وتقنية المعلومات
Data Science & AI	डेटा साइंस और AI	علم البيانات والذكاء الاصطناعي
Engineering	इंजीनियरिंग	الهندسة
Design & Creative	डिज़ाइन और क्रिएटिव	التصميم والإبداع
Healthcare	हेल्थकेयर	الرعاية الصحية
Education & Training	शिक्षा और प्रशिक्षण	التعليم والتدريب
Customer Support	कस्टमर सपोर्ट	دعم العملاء
Type the role, then press Enter	भूमिका लिखें, फिर Enter दबाएँ	اكتب الدور ثم اضغط Enter
Paste the company's job description. We'll tailor your resume and prepare interview questions and a mock test for this role.	कंपनी का जॉब विवरण पेस्ट करें। हम इस भूमिका के लिए आपका रिज़्यूमे तैयार करेंगे और इंटरव्यू प्रश्न व मॉक टेस्ट बनाएँगे।	الصق الوصف الوظيفي للشركة. سنكيّف سيرتك الذاتية ونجهز أسئلة المقابلة واختبارًا تجريبيًا لهذا الدور.
Matched skills	मेल खाते कौशल	المهارات المطابقة
Missing skills	छूटे कौशल	المهارات الناقصة
Likely interview questions	संभावित इंटरव्यू प्रश्न	أسئلة المقابلة المحتملة
Your progress	आपकी प्रगति	تقدمك
Applications and offers	आवेदन और ऑफ़र	الطلبات والعروض
Profile and resume	प्रोफ़ाइल और रिज़्यूमे	الملف الشخصي والسيرة الذاتية
Skills to improve	सुधारने योग्य कौशल	مهارات للتحسين
Interview call	इंटरव्यू कॉल	دعوة مقابلة
Unconfirmed	अपुष्ट	غير مؤكد
Confirmed	पुष्ट	مؤكد
Applied	आवेदन किया	تم التقديم
Placed	प्लेस्ड	تم التعيين
Placed (joined)	प्लेस्ड (जॉइन किया)	تم التعيين (التحق)
What happened	क्या हुआ	ماذا حدث
Nothing added yet.	अभी कुछ नहीं जोड़ा गया।	لم تتم إضافة شيء بعد.
Your resume, practice and applications over time.	समय के साथ आपका रिज़्यूमे, अभ्यास और आवेदन।	سيرتك الذاتية وتدريبك وطلباتك بمرور الوقت.
Add what happens with your applications. Offers and placements stay unconfirmed until your placement team confirms them.	अपने आवेदनों का हाल जोड़ें। ऑफ़र और प्लेसमेंट तब तक अपुष्ट रहते हैं जब तक प्लेसमेंट टीम पुष्टि न करे।	أضف ما يحدث لطلباتك. تبقى العروض والتعيينات غير مؤكدة حتى يؤكدها فريق التوظيف.
Repeats this search every day at the time you choose and shows only what is new.	यह खोज हर दिन आपके चुने समय पर दोहराता है और केवल नया दिखाता है।	يكرر هذا البحث كل يوم في الوقت الذي تختاره ويعرض الجديد فقط.
Research Methods	रिसर्च मेथड्स	مناهج البحث
Placement team	प्लेसमेंट टीम	فريق التوظيف
Institutions	संस्थान	المؤسسات
Institution	संस्थान	المؤسسة
Your institution	आपका संस्थान	مؤسستك
Report	रिपोर्ट	التقرير
Students	छात्र	الطلاب
Follow-up	फ़ॉलो-अप	المتابعة
Section	अनुभाग	القسم
Batch	बैच	الدفعة
Course	कोर्स	المقرر
Specialisation	स्पेशलाइज़ेशन	التخصص
Compare by	इसके अनुसार तुलना	قارن حسب
All batches	सभी बैच	كل الدفعات
All courses	सभी कोर्स	كل المقررات
All specialisations	सभी स्पेशलाइज़ेशन	كل التخصصات
Download Excel	Excel डाउनलोड करें	تنزيل Excel
Company readiness	कंपनी के लिए तैयारी	الجاهزية للشركات
Invite students	छात्रों को आमंत्रित करें	دعوة الطلاب
Invited students	आमंत्रित छात्र	الطلاب المدعوون
Invite	आमंत्रित करें	دعوة
Email the invitation	आमंत्रण ईमेल करें	أرسل الدعوة بالبريد الإلكتروني
Share a job description	जॉब विवरण साझा करें	شارك وصفًا وظيفيًا
Shared job descriptions	साझा किए गए जॉब विवरण	الأوصاف الوظيفية المشتركة
Share with	इनके साथ साझा करें	شارك مع
Share with students	छात्रों के साथ साझा करें	شارك مع الطلاب
Students who need a nudge	जिन छात्रों को याद दिलाना है	طلاب يحتاجون إلى تذكير
Inactive for	इतने समय से निष्क्रिय	غير نشط منذ
Send reminder to selected	चुने गए छात्रों को याद दिलाएँ	أرسل تذكيرًا للمحددين
Share my progress	मेरी प्रगति साझा करें	شارك تقدمي
Decline	अस्वीकार करें	رفض
Stop sharing	साझा करना बंद करें	أوقف المشاركة
They can see	वे देख सकते हैं	يمكنهم رؤية
They cannot see	वे नहीं देख सकते	لا يمكنهم رؤية
What they can and cannot see	वे क्या देख सकते हैं और क्या नहीं	ما يمكنهم رؤيته وما لا يمكنهم
You can stop sharing at any time on Privacy & my data.	आप गोपनीयता और मेरा डेटा में कभी भी साझा करना बंद कर सकते हैं।	يمكنك إيقاف المشاركة في أي وقت من صفحة الخصوصية وبياناتي.
No placement team has invited you. When one does, you choose here whether to share your progress with them.	किसी प्लेसमेंट टीम ने आपको आमंत्रित नहीं किया है। आमंत्रण आने पर आप यहाँ तय करेंगे कि अपनी प्रगति साझा करनी है या नहीं।	لم يدعُك أي فريق توظيف بعد. عندما يحدث ذلك، تختار هنا ما إذا كنت تشارك تقدمك معه.
Sharing	साझा कर रहे हैं	يشارك
Invited	आमंत्रित	مدعو
Declined	अस्वीकृत	مرفوض
Stopped sharing	साझा करना बंद किया	أوقف المشاركة
Needs support	सहायता चाहिए	يحتاج إلى دعم
Not started	शुरू नहीं किया	لم يبدأ
Readiness	तैयारी	الجاهزية
Last active	अंतिम सक्रियता	آخر نشاط
Add as confirmed	पुष्ट के रूप में जोड़ें	أضف كمؤكد
Confirm	पुष्टि करें	تأكيد
Mark unconfirmed	अपुष्ट चिह्नित करें	وضع علامة غير مؤكد
Added by your placement team	आपकी प्लेसमेंट टीम ने जोड़ा	أضافه فريق التوظيف
New institution	नया संस्थान	مؤسسة جديدة
Institution name	संस्थान का नाम	اسم المؤسسة
Placement team emails	प्लेसमेंट टीम के ईमेल	البريد الإلكتروني لفريق التوظيف
Create	बनाएँ	إنشاء
Search name or email	नाम या ईमेल खोजें	ابحث بالاسم أو البريد الإلكتروني
Sharing progress	प्रगति साझा कर रहे हैं	يشاركون التقدم
Active in 7 days	7 दिनों में सक्रिय	نشط خلال 7 أيام
Average readiness	औसत तैयारी	متوسط الجاهزية
Offers	ऑफ़र	العروض
Request a placement team account	प्लेसमेंट टीम खाते का अनुरोध करें	اطلب حساب فريق التوظيف
Placement team? Request an account	प्लेसमेंट टीम? खाते का अनुरोध करें	فريق توظيف؟ اطلب حسابًا
Placement team account	प्लेसमेंट टीम खाता	حساب فريق التوظيف
Account requests	खाता अनुरोध	طلبات الحسابات
Waiting for review	समीक्षा की प्रतीक्षा	بانتظار المراجعة
Approved	स्वीकृत	تمت الموافقة
Show	दिखाएँ	عرض
Send request	अनुरोध भेजें	إرسال الطلب
Your role	आपकी भूमिका	دورك
Website	वेबसाइट	الموقع الإلكتروني
City	शहर	المدينة
Anything else	कुछ और	أي شيء آخر
Other placement team emails	प्लेसमेंट टीम के अन्य ईमेल	بريد إلكتروني آخر لفريق التوظيف
Approve and create account	स्वीकृत करें और खाता बनाएँ	وافق وأنشئ الحساب
Note to the college	कॉलेज के लिए नोट	ملاحظة للكلية
Choose	चुनें	اختر
Under 200	200 से कम	أقل من 200
200 to 1,000	200 से 1,000	من 200 إلى 1,000
1,000 to 5,000	1,000 से 5,000	من 1,000 إلى 5,000
More than 5,000	5,000 से अधिक	أكثر من 5,000
Add more target roles on Run & profile to search more titles.	ज़्यादा पद खोजने के लिए Run & profile पर और लक्षित भूमिकाएँ जोड़ें।	أضف أدوارًا مستهدفة أخرى في Run & profile للبحث عن مسميات أكثر.
Cover letter	कवर लेटर	خطاب التقديم
Company research	कंपनी रिसर्च	بحث عن الشركة
AI features	AI सुविधाएँ	ميزات الذكاء الاصطناعي
Turn on AI features?	AI सुविधाएँ चालू करें?	هل تريد تشغيل ميزات الذكاء الاصطناعي؟
Turn on	चालू करें	تشغيل
Allow AI for this?	क्या इसके लिए AI की अनुमति दें?	هل تسمح باستخدام الذكاء الاصطناعي لهذا؟
Allow and continue	अनुमति दें और जारी रखें	اسمح وتابع
Allow AI and continue	AI की अनुमति दें और जारी रखें	اسمح بالذكاء الاصطناعي وتابع
Write my cover letter	मेरा कवर लेटर लिखें	اكتب خطاب التقديم
Write again	फिर से लिखें	اكتب مرة أخرى
Tone	टोन	الأسلوب
Formal	औपचारिक	رسمي
Friendly	दोस्ताना	ودّي
Hiring manager	हायरिंग मैनेजर	مدير التوظيف
Your notes	आपके नोट्स	ملاحظاتك
About the company	कंपनी के बारे में	عن الشركة
Use company research when the box above is empty	ऊपर का बॉक्स खाली हो तो कंपनी रिसर्च का उपयोग करें	استخدم بحث الشركة عندما يكون المربع أعلاه فارغًا
Subject line	विषय पंक्ति	سطر الموضوع
Your letter	आपका पत्र	خطابك
Copy	कॉपी करें	نسخ
Download Word	Word डाउनलोड करें	تنزيل Word
Check before sending	भेजने से पहले जाँचें	تحقق قبل الإرسال
How your CV matches the job	आपका CV नौकरी से कैसे मेल खाता है	مدى تطابق سيرتك الذاتية مع الوظيفة
Requirement	आवश्यकता	المتطلب
Your evidence	आपका प्रमाण	دليلك
Strong	मज़बूत	قوي
Partial	आंशिक	جزئي
Not shown	नहीं दिखाया गया	غير ظاهر
Answer these to make the letter stronger	पत्र को मज़बूत बनाने के लिए इनके उत्तर दें	أجب عن هذه لتقوية الخطاب
Add my answers and rewrite	मेरे उत्तर जोड़ें और फिर से लिखें	أضف إجاباتي وأعد الكتابة
Recent news	हाल की खबरें	أحدث الأخبار
Funding	फंडिंग	التمويل
Products and services	उत्पाद और सेवाएँ	المنتجات والخدمات
Leadership	नेतृत्व	القيادة
Hiring trends	भर्ती के रुझान	اتجاهات التوظيف
Talking points for your letter or interview	आपके पत्र या इंटरव्यू के लिए बातें	نقاط لخطابك أو مقابلتك
Sources	स्रोत	المصادر
Search again	फिर से खोजें	ابحث مرة أخرى
Your AI coach	आपका AI कोच	مدربك بالذكاء الاصطناعي
Written from your own scores. One note a day.	आपके अपने स्कोर से लिखा गया। दिन में एक नोट।	مكتوب من درجاتك. ملاحظة واحدة يوميًا.
Write a new note	नया नोट लिखें	اكتب ملاحظة جديدة
Going well	अच्छा चल रहा है	يسير جيدًا
Focus on	इस पर ध्यान दें	ركّز على
Next 7 days	अगले 7 दिन	الأيام السبعة القادمة
AI review	AI समीक्षा	مراجعة بالذكاء الاصطناعي
Get my AI review	मेरी AI समीक्षा पाएँ	احصل على مراجعتي
Your mistakes	आपकी गलतियाँ	أخطاؤك
7-day study plan	7 दिन की पढ़ाई योजना	خطة دراسة لمدة 7 أيام
Company sites (AI web search)	कंपनी साइटें (AI वेब खोज)	مواقع الشركات (بحث ويب بالذكاء الاصطناعي)
Your applications	आपके आवेदन	طلباتك
Jobs you applied to from your leads. Email applications are added when they are sent.	आपकी लीड्स से जिन नौकरियों के लिए आपने आवेदन किया। ईमेल आवेदन भेजे जाने पर जुड़ जाते हैं।	الوظائف التي تقدمت لها من فرصك. تُضاف طلبات البريد الإلكتروني عند إرسالها.
Apply	आवेदन करें	تقدّم
Apply kit	आवेदन किट	حزمة التقديم
Your resume for this job	इस नौकरी के लिए आपका रिज़्यूमे	سيرتك الذاتية لهذه الوظيفة
Open cover letter	कवर लेटर खोलें	افتح خطاب التقديم
Apply on the job's page	नौकरी के पेज पर आवेदन करें	تقدّم في صفحة الوظيفة
Open the application page	आवेदन पेज खोलें	افتح صفحة التقديم
Record it	इसे दर्ज करें	سجّله
I have applied	मैंने आवेदन कर दिया	لقد تقدّمت
I have not applied	मैंने आवेदन नहीं किया	لم أتقدّم
Applied on	आवेदन की तारीख	تاريخ التقديم
How	कैसे	الطريقة
Posting	पोस्टिंग	الإعلان
Email sent by the tool	टूल द्वारा भेजा गया ईमेल	بريد أرسلته الأداة
On the job's page	नौकरी के पेज पर	في صفحة الوظيفة
Email waiting for your approval	आपकी स्वीकृति की प्रतीक्षा में ईमेल	بريد بانتظار موافقتك
Email being sent	ईमेल भेजा जा रहा है	جارٍ إرسال البريد
Written from your resume for this job, so the letter and resume agree.	इस नौकरी के आपके रिज़्यूमे से लिखा गया, ताकि पत्र और रिज़्यूमे मेल खाएँ।	مكتوب من سيرتك لهذه الوظيفة، ليتوافق الخطاب مع السيرة.
Written from your main resume (no job-specific resume for this job yet).	आपके मुख्य रिज़्यूमे से लिखा गया (इस नौकरी के लिए अभी अलग रिज़्यूमे नहीं है)।	مكتوب من سيرتك الأساسية (لا توجد سيرة خاصة بهذه الوظيفة بعد).
Saved to Your applications.	आपके आवेदनों में सहेजा गया।	حُفظ في طلباتك.
A few details about you, once. They help Kairoz support you and your college.	आपके बारे में कुछ जानकारी, एक बार। इससे Kairoz आपकी और आपके कॉलेज की मदद कर पाता है।	بعض التفاصيل عنك، مرة واحدة. تساعد Kairoz على دعمك ودعم كليتك.
A public email domain would let anyone in. Approve single emails instead.	सार्वजनिक ईमेल डोमेन से कोई भी आ सकता है। इसके बजाय अलग-अलग ईमेल स्वीकृत करें।	نطاق بريد عام يسمح لأي شخص بالدخول. وافق على عناوين بريد فردية بدلًا من ذلك.
Access	एक्सेस	الوصول
Access is by approval for now. Tell us who you are and Kairoz will get back to you.	अभी एक्सेस स्वीकृति से मिलता है। बताइए आप कौन हैं, Kairoz आपसे संपर्क करेगा।	الوصول حاليًا بالموافقة فقط. أخبرنا من أنت وستتواصل معك Kairoz.
Access requests	एक्सेस अनुरोध	طلبات الوصول
Add domain	डोमेन जोड़ें	إضافة نطاق
Add email	ईमेल जोड़ें	إضافة بريد إلكتروني
Admin access required.	एडमिन एक्सेस आवश्यक है।	يلزم وصول المسؤول.
Always allowed	हमेशा अनुमति	مسموح دائمًا
Approved college domains	स्वीकृत कॉलेज डोमेन	نطاقات الكليات المعتمدة
Approved domain	स्वीकृत डोमेन	نطاق معتمد
Approved email	स्वीकृत ईमेल	بريد معتمد
Approved emails	स्वीकृत ईमेल	عناوين البريد المعتمدة
Approved.	स्वीकृत।	تمت الموافقة.
Approved. They have been emailed.	स्वीकृत। उन्हें ईमेल भेज दिया गया है।	تمت الموافقة. أُرسل إليهم بريد إلكتروني.
Approve	स्वीकृत करें	موافقة
The email you give becomes the placement team's sign-in, so use your official college email.	आपके द्वारा दिया गया ईमेल प्लेसमेंट टीम का साइन-इन बनेगा, इसलिए अपने कॉलेज का आधिकारिक ईमेल इस्तेमाल करें।	يصبح البريد الذي تدخله بريد تسجيل دخول فريق التوظيف، لذا استخدم بريد كليتك الرسمي.
Enter your official email.	अपना आधिकारिक ईमेल लिखें।	أدخل بريدك الرسمي.
This email already has a placement team account. Sign in on Placement team.	इस ईमेल का पहले से प्लेसमेंट टीम खाता है। प्लेसमेंट टीम पर साइन इन करें।	لهذا البريد حساب فريق توظيف بالفعل. سجّل الدخول من فريق التوظيف.
invited	आमंत्रित	مدعوون
registered	पंजीकृत	مسجّلون
agreed to share	साझा करने के लिए सहमत	وافقوا على المشاركة
active in the last 7 days	पिछले 7 दिनों में सक्रिय	نشطون في آخر 7 أيام
A CSV with year, programme, specialisation, graduating, placed, higher_studies, median_fixed, median_total. Leave programme empty for the college total.	year, programme, specialisation, graduating, placed, higher_studies, median_fixed, median_total वाली CSV फ़ाइल। कॉलेज के कुल के लिए programme खाली छोड़ें।	ملف CSV يحتوي على year وprogramme وspecialisation وgraduating وplaced وhigher_studies وmedian_fixed وmedian_total. اترك programme فارغًا لإجمالي الكلية.
Academic details	शैक्षणिक विवरण	التفاصيل الأكاديمية
Accepted	स्वीकार किया	مقبول
Accepted offer	स्वीकार किया गया ऑफ़र	العرض المقبول
Active backlogs	सक्रिय बैकलॉग	المواد المتأخرة الحالية
Active backlogs allowed	अनुमत सक्रिय बैकलॉग	المواد المتأخرة المسموح بها
Active in the last 7 days	पिछले 7 दिनों में सक्रिय	نشط في آخر 7 أيام
Add	जोड़ें	إضافة
Add a job description	जॉब डिस्क्रिप्शन जोड़ें	إضافة وصف وظيفي
Add a student	छात्र जोड़ें	إضافة طالب
Add batch	बैच जोड़ें	إضافة دفعة
Add details	विवरण जोड़ें	إضافة التفاصيل
Add earlier years	पिछले वर्ष जोड़ें	إضافة السنوات السابقة
Add it to these students' own job description list	इसे इन छात्रों की अपनी जॉब डिस्क्रिप्शन सूची में जोड़ें	أضفه إلى قائمة الأوصاف الوظيفية الخاصة بهؤلاء الطلاب
Add note	नोट जोड़ें	إضافة ملاحظة
Add offer	ऑफ़र जोड़ें	إضافة عرض
Add one	एक जोड़ें	أضف واحدًا
Add programme	प्रोग्राम जोड़ें	إضافة برنامج
Add the joining date for an accepted offer.	स्वीकार किए गए ऑफ़र की जॉइनिंग तारीख जोड़ें।	أضف تاريخ الالتحاق للعرض المقبول.
Add them in Settings first.	पहले इन्हें सेटिंग्स में जोड़ें।	أضفها في الإعدادات أولًا.
Add to follow-up	फ़ॉलो-अप में जोड़ें	إضافة إلى المتابعة
Add your academic details for	अपने शैक्षणिक विवरण जोड़ें:	أضف تفاصيلك الأكاديمية لـ
Added job description	जॉब डिस्क्रिप्शन जोड़ा	أضاف وصفًا وظيفيًا
Added offer	ऑफ़र जोड़ा	أضاف عرضًا
Added to the follow-up list.	फ़ॉलो-अप सूची में जोड़ा गया।	أُضيف إلى قائمة المتابعة.
Agree and continue	सहमत हों और आगे बढ़ें	الموافقة والمتابعة
Agree to share with your college first.	पहले अपने कॉलेज के साथ साझा करने के लिए सहमत हों।	وافق على المشاركة مع كليتك أولًا.
Agreed to share	साझा करने के लिए सहमत	وافق على المشاركة
All job descriptions	सभी जॉब डिस्क्रिप्शन	كل الأوصاف الوظيفية
All levels	सभी स्तर	كل المستويات
All programmes	सभी प्रोग्राम	كل البرامج
All students	सभी छात्र	كل الطلاب
Anyone	कोई भी	أي شخص
Batch *	बैच *	الدفعة *
Batch ending in	इस वर्ष समाप्त होने वाला बैच	الدفعة المنتهية في
Batch not found.	बैच नहीं मिला।	لم يتم العثور على الدفعة.
Batches	बैच	الدفعات
Batches (none ticked: all)	बैच (कोई न चुना: सभी)	الدفعات (بدون تحديد: الكل)
By programme and batch	प्रोग्राम और बैच के अनुसार	حسب البرنامج والدفعة
CGPA or percentage	CGPA या प्रतिशत	المعدل التراكمي أو النسبة المئوية
CGPA scale must be 4, 5, 10 or 100	CGPA पैमाना 4, 5, 10 या 100 होना चाहिए	يجب أن يكون مقياس المعدل 4 أو 5 أو 10 أو 100
CGPA scale must be 4, 5, 10 or 100 (percentage).	CGPA पैमाना 4, 5, 10 या 100 (प्रतिशत) होना चाहिए।	يجب أن يكون مقياس المعدل 4 أو 5 أو 10 أو 100 (نسبة مئوية).
CSV file	CSV फ़ाइल	ملف CSV
Can view all students	सभी छात्रों को देख सकते हैं	يمكنه عرض كل الطلاب
Can view and update all students	सभी छात्रों को देख और अपडेट कर सकते हैं	يمكنه عرض كل الطلاب وتحديثهم
Can view and update all students, and change settings	सभी छात्रों को देख और अपडेट कर सकते हैं, और सेटिंग्स बदल सकते हैं	يمكنه عرض كل الطلاب وتحديثهم وتغيير الإعدادات
Can view students of one programme	एक प्रोग्राम के छात्रों को देख सकते हैं	يمكنه عرض طلاب برنامج واحد
Change rules	नियम बदलें	تغيير القواعد
Changed score settings	स्कोर सेटिंग्स बदलीं	غيّر إعدادات الدرجة
Changed staff access	स्टाफ़ एक्सेस बदला	غيّر وصول الموظفين
Choose a person from your college's staff.	अपने कॉलेज के स्टाफ़ में से किसी को चुनें।	اختر شخصًا من موظفي كليتك.
Choose a programme	प्रोग्राम चुनें	اختر برنامجًا
Choose a programme from the list, or all programmes.	सूची से प्रोग्राम चुनें, या सभी प्रोग्राम।	اختر برنامجًا من القائمة، أو كل البرامج.
Choose a programme from the list.	सूची से प्रोग्राम चुनें।	اختر برنامجًا من القائمة.
Choose a programme to view as its director.	उसके निदेशक के रूप में देखने के लिए प्रोग्राम चुनें।	اختر برنامجًا لعرضه كمديره.
Choose fixed pay or fixed plus variable.	फ़िक्स्ड वेतन या फ़िक्स्ड और वेरिएबल चुनें।	اختر الراتب الثابت أو الثابت مع المتغير.
Choose job, higher studies or own venture.	नौकरी, उच्च शिक्षा या अपना व्यवसाय चुनें।	اختر وظيفة أو دراسات عليا أو مشروعًا خاصًا.
Choose placed, higher studies, own venture, still looking or opted out.	प्लेस्ड, उच्च शिक्षा, अपना व्यवसाय, अभी तलाश में या बाहर चुनें।	اختر: توظّف، دراسات عليا، مشروع خاص، لا يزال يبحث، أو انسحب.
Choose placement cell head, placement staff, Dean or programme director.	प्लेसमेंट सेल प्रमुख, प्लेसमेंट स्टाफ़, डीन या प्रोग्राम निदेशक चुनें।	اختر رئيس خلية التوظيف أو موظف التوظيف أو العميد أو مدير البرنامج.
Choose the CSV file.	CSV फ़ाइल चुनें।	اختر ملف CSV.
Choose the director's programme.	निदेशक का प्रोग्राम चुनें।	اختر برنامج المدير.
Choose the offer the student accepted.	छात्र द्वारा स्वीकार किया गया ऑफ़र चुनें।	اختر العرض الذي قبله الطالب.
Choose the offer you accepted, with its joining date.	अपना स्वीकार किया गया ऑफ़र उसकी जॉइनिंग तारीख के साथ चुनें।	اختر العرض الذي قبلته، مع تاريخ الالتحاق.
Choose the student and write the reason.	छात्र चुनें और कारण लिखें।	اختر الطالب واكتب السبب.
Choose your batch from the list.	सूची से अपना बैच चुनें।	اختر دفعتك من القائمة.
Choose your plan after graduation.	स्नातक के बाद की अपनी योजना चुनें।	اختر خطتك بعد التخرج.
Choose your programme and batch from the list.	सूची से अपना प्रोग्राम और बैच चुनें।	اختر برنامجك ودفعتك من القائمة.
Choose your programme and specialisation from the list.	सूची से अपना प्रोग्राम और विशेषज्ञता चुनें।	اختر برنامجك وتخصصك من القائمة.
Class 10 %	कक्षा 10 %	الصف العاشر %
Class 10 marks	कक्षा 10 के अंक	درجات الصف العاشر
Class 10 marks (%)	कक्षा 10 के अंक (%)	درجات الصف العاشر (%)
Class 12 %	कक्षा 12 %	الصف الثاني عشر %
Class 12 marks	कक्षा 12 के अंक	درجات الصف الثاني عشر
Class 12 marks (%)	कक्षा 12 के अंक (%)	درجات الصف الثاني عشر (%)
Close a season	सीज़न बंद करें	إغلاق موسم
Close job	नौकरी बंद करें	إغلاق الوظيفة
Close season	सीज़न बंद करें	إغلاق الموسم
Closed	बंद	مغلق
Closed season	सीज़न बंद किया	أغلق موسمًا
Closes	बंद होता है	يُغلق
Closes on	बंद होने की तारीख	تاريخ الإغلاق
College	कॉलेज	الكلية
Company *	कंपनी *	الشركة *
Confirm details	विवरण की पुष्टि करें	تأكيد التفاصيل
Confirm outcome	परिणाम की पुष्टि करें	تأكيد النتيجة
Confirm the offer first.	पहले ऑफ़र की पुष्टि करें।	أكّد العرض أولًا.
Confirmed by your college	आपके कॉलेज द्वारा पुष्टि	مؤكد من كليتك
Confirmed by your college.	आपके कॉलेज द्वारा पुष्टि की गई।	أكدته كليتك.
Confirmed by your college. Changing anything sends it back for confirmation.	आपके कॉलेज द्वारा पुष्टि की गई। कुछ भी बदलने पर यह फिर से पुष्टि के लिए जाएगा।	أكدته كليتك. أي تغيير يعيده للتأكيد.
Confirmed details	विवरण की पुष्टि की	أكّد التفاصيل
Confirmed offer	ऑफ़र की पुष्टि की	أكّد العرض
Confirmed outcome	परिणाम की पुष्टि की	أكّد النتيجة
Correct details	विवरण सुधारें	تصحيح التفاصيل
Corrected details	विवरण सुधारे	صحّح التفاصيل
Current CGPA or percentage *	वर्तमान CGPA या प्रतिशत *	المعدل التراكمي الحالي أو النسبة *
Cut-offs must be from 1 to 100.	कट-ऑफ़ 1 से 100 के बीच होने चाहिए।	يجب أن تكون الحدود من 1 إلى 100.
Dean	डीन	العميد
Delete	हटाएँ	حذف
Deleted offer	ऑफ़र हटाया	حذف عرضًا
Details confirmed	विवरण पुष्ट	التفاصيل مؤكدة
Details confirmed.	विवरण की पुष्टि हुई।	تم تأكيد التفاصيل.
Details not confirmed	विवरण पुष्ट नहीं	التفاصيل غير مؤكدة
Details saved and confirmed.	विवरण सहेजे गए और पुष्टि हुई।	تم حفظ التفاصيل وتأكيدها.
Download as Excel.	Excel के रूप में डाउनलोड करें।	نزّل بصيغة Excel.
Download as PDF or Excel.	PDF या Excel के रूप में डाउनलोड करें।	نزّل بصيغة PDF أو Excel.
Downloaded report	रिपोर्ट डाउनलोड की	نزّل التقرير
Downloaded shortlist	शॉर्टलिस्ट डाउनलोड की	نزّل القائمة المختصرة
Downloaded student list	छात्र सूची डाउनलोड की	نزّل قائمة الطلاب
Due	नियत तारीख	الموعد
Each of resume, tests and interviews at least	रिज़्यूमे, टेस्ट और इंटरव्यू में से हर एक कम से कम	كل من السيرة الذاتية والاختبارات والمقابلات على الأقل
Each weight must be from 0 to 100.	हर वेटेज 0 से 100 के बीच होना चाहिए।	يجب أن يكون كل وزن من 0 إلى 100.
Eligible	पात्र	مؤهل
End year	अंतिम वर्ष	سنة الانتهاء
Enter the company.	कंपनी लिखें।	أدخل الشركة.
Enter the start and end year.	प्रारंभ और अंतिम वर्ष लिखें।	أدخل سنة البداية والنهاية.
Enter your current CGPA or percentage.	अपना वर्तमान CGPA या प्रतिशत लिखें।	أدخل معدلك التراكمي الحالي أو نسبتك.
Enter your roll number or student ID.	अपना रोल नंबर या छात्र ID लिखें।	أدخل رقمك الجامعي أو رقم الطالب.
Every opened record and every download, newest first.	हर खोला गया रिकॉर्ड और हर डाउनलोड, नवीनतम पहले।	كل سجل فُتح وكل تنزيل، الأحدث أولًا.
Everyone invited	सभी आमंत्रित	كل المدعوين
Everyone is eligible.	सभी पात्र हैं।	الجميع مؤهلون.
Final outcome	अंतिम परिणाम	النتيجة النهائية
Fixed pay a year	वार्षिक फ़िक्स्ड वेतन	الراتب الثابت سنويًا
Fixed pay only	केवल फ़िक्स्ड वेतन	الراتب الثابت فقط
Fixed plus variable	फ़िक्स्ड और वेरिएबल	الثابت مع المتغير
Follow-up not found.	फ़ॉलो-अप नहीं मिला।	لم يتم العثور على المتابعة.
From the student	छात्र द्वारा	من الطالب
Graduating	स्नातक होने वाले	المتخرجون
Graduation %	स्नातक %	التخرج %
Graduation marks	स्नातक के अंक	درجات التخرج
Graduation marks (%)	स्नातक के अंक (%)	درجات التخرج (%)
Handled by	ज़िम्मेदार	المسؤول
Hidden	छिपा	مخفي
Hidden programme	छिपा प्रोग्राम	برنامج مخفي
Hide	छिपाएँ	إخفاء
Higher studies	उच्च शिक्षा	دراسات عليا
Higher studies %	उच्च शिक्षा %	الدراسات العليا %
Highest score	सबसे ऊँचा स्कोर	أعلى درجة
I accepted this offer	मैंने यह ऑफ़र स्वीकार किया	قبلت هذا العرض
I agree to share this with my institute. I can withdraw at any time.	मैं इसे अपने संस्थान के साथ साझा करने के लिए सहमत हूँ। मैं कभी भी वापस ले सकता/सकती हूँ।	أوافق على مشاركة هذا مع مؤسستي. يمكنني الانسحاب في أي وقت.
Improving	सुधार हो रहा है	في تحسّن
Improving from	सुधार हो रहा है, से	في تحسّن من
In progress	प्रगति पर	قيد التنفيذ
In use	उपयोग में	قيد الاستخدام
Invitations	आमंत्रण	الدعوات
Job Ready	नौकरी के लिए तैयार	جاهز للوظيفة
Job Ready at	नौकरी के लिए तैयार, पर	جاهز للوظيفة عند
Job description not found.	जॉब डिस्क्रिप्शन नहीं मिला।	لم يتم العثور على الوصف الوظيفي.
Joining date	जॉइनिंग तारीख	تاريخ الالتحاق
Kairoz admin. Every record you open is logged.	Kairoz एडमिन। आपके द्वारा खोला गया हर रिकॉर्ड दर्ज होता है।	مسؤول Kairoz. يُسجَّل كل سجل تفتحه.
Keep at least one placement cell head.	कम से कम एक प्लेसमेंट सेल प्रमुख रखें।	أبقِ رئيسًا واحدًا على الأقل لخلية التوظيف.
Last activity	अंतिम गतिविधि	آخر نشاط
Letter	पत्र	الخطاب
Level	स्तर	المستوى
Longest inactive	सबसे लंबे समय से निष्क्रिय	الأطول خمولًا
Lowest score	सबसे कम स्कोर	أدنى درجة
Manage sharing	साझा करना प्रबंधित करें	إدارة المشاركة
Me	मैं	أنا
Median fixed + variable	माध्य फ़िक्स्ड + वेरिएबल	الوسيط الثابت + المتغير
Median fixed pay	माध्य फ़िक्स्ड वेतन	وسيط الراتب الثابت
Minimum CGPA (out of 10)	न्यूनतम CGPA (10 में से)	الحد الأدنى للمعدل (من 10)
Mock interviews	मॉक इंटरव्यू	المقابلات التجريبية
Mock tests	मॉक टेस्ट	الاختبارات التجريبية
My outcome this season	इस सीज़न में मेरा परिणाम	نتيجتي هذا الموسم
My readiness	मेरी तैयारी	جاهزيتي
Needs Attention	ध्यान देने की ज़रूरत	يحتاج إلى اهتمام
Next	अगला	التالي
No activity yet	अभी तक कोई गतिविधि नहीं	لا نشاط بعد
No backlogs	कोई बैकलॉग नहीं	بلا مواد متأخرة
No college has been set up yet.	अभी तक कोई कॉलेज सेट नहीं किया गया।	لم يتم إعداد أي كلية بعد.
No college has invited you	किसी कॉलेज ने आपको आमंत्रित नहीं किया है	لم تدعُك أي كلية
No college has invited you.	किसी कॉलेज ने आपको आमंत्रित नहीं किया है।	لم تدعُك أي كلية.
No final outcome yet.	अभी कोई अंतिम परिणाम नहीं।	لا توجد نتيجة نهائية بعد.
No job descriptions yet.	अभी कोई जॉब डिस्क्रिप्शन नहीं।	لا توجد أوصاف وظيفية بعد.
No letter was uploaded for this offer.	इस ऑफ़र के लिए कोई पत्र अपलोड नहीं हुआ।	لم يُرفع خطاب لهذا العرض.
No notes yet.	अभी कोई नोट नहीं।	لا ملاحظات بعد.
No offers recorded yet.	अभी कोई ऑफ़र दर्ज नहीं।	لم تُسجَّل عروض بعد.
No offers yet.	अभी कोई ऑफ़र नहीं।	لا عروض بعد.
No record.	कोई रिकॉर्ड नहीं।	لا يوجد سجل.
No score	कोई स्कोर नहीं	لا درجة
No seasons closed yet.	अभी कोई सीज़न बंद नहीं हुआ।	لم يُغلق أي موسم بعد.
No students are sharing their progress yet	अभी कोई छात्र अपनी प्रगति साझा नहीं कर रहा	لا يشارك أي طالب تقدمه بعد
No students match.	कोई छात्र मेल नहीं खाता।	لا يوجد طلاب مطابقون.
Nobody	कोई नहीं	لا أحد
Nobody invited yet.	अभी किसी को आमंत्रित नहीं किया।	لم يُدعَ أحد بعد.
Nobody meets the rules yet.	अभी कोई नियमों पर खरा नहीं उतरता।	لا أحد يستوفي القواعد بعد.
Nobody needs help right now.	अभी किसी को मदद की ज़रूरत नहीं।	لا أحد يحتاج إلى مساعدة الآن.
Nobody on this list.	इस सूची में कोई नहीं।	لا أحد في هذه القائمة.
Nobody yet	अभी कोई नहीं	لا أحد بعد
Not Yet Assessed	अभी आकलन नहीं हुआ	لم يُقيَّم بعد
Not accepted	स्वीकार नहीं किया	غير مقبول
Not confirmed	पुष्टि नहीं	غير مؤكد
Not confirmed yet	अभी पुष्टि नहीं हुई	لم يُؤكَّد بعد
Not given	नहीं दिया	غير مُدخل
Not on the follow-up list.	फ़ॉलो-अप सूची में नहीं।	ليس في قائمة المتابعة.
Note	नोट	ملاحظة
Note saved.	नोट सहेजा गया।	تم حفظ الملاحظة.
Notes	नोट्स	الملاحظات
Nothing yet.	अभी कुछ नहीं।	لا شيء بعد.
Offer added.	ऑफ़र जोड़ा गया।	تمت إضافة العرض.
Offer conversion %	ऑफ़र रूपांतरण %	نسبة التحويل إلى عروض %
Offer date	ऑफ़र तारीख	تاريخ العرض
Offer deleted.	ऑफ़र हटाया गया।	تم حذف العرض.
Offer not found.	ऑफ़र नहीं मिला।	لم يتم العثور على العرض.
Offer or admission letter	ऑफ़र या प्रवेश पत्र	خطاب العرض أو القبول
Offer saved. Your college will confirm it.	ऑफ़र सहेजा गया। आपका कॉलेज इसकी पुष्टि करेगा।	تم حفظ العرض. ستؤكده كليتك.
Offered	ऑफ़र किया	تاريخ العرض
Official email	आधिकारिक ईमेल	البريد الرسمي
On follow-up	फ़ॉलो-अप पर	في المتابعة
Only a college's placement team can open this.	इसे केवल कॉलेज की प्लेसमेंट टीम खोल सकती है।	لا يفتح هذا إلا فريق التوظيف في الكلية.
Only the placement cell head can change settings.	सेटिंग्स केवल प्लेसमेंट सेल प्रमुख बदल सकते हैं।	لا يغيّر الإعدادات إلا رئيس خلية التوظيف.
Open Job Hunting Agent	Job Hunting Agent खोलें	فتح وكيل البحث عن عمل
Open and in progress	खुले और प्रगति पर	المفتوحة وقيد التنفيذ
Open job descriptions	खुले जॉब डिस्क्रिप्शन	الأوصاف الوظيفية المفتوحة
Open resume	रिज़्यूमे खोलें	فتح السيرة الذاتية
Open the follow-up list	फ़ॉलो-अप सूची खोलें	فتح قائمة المتابعة
Open to all	सभी के लिए खुला	مفتوح للجميع
Opened offer letter	ऑफ़र पत्र खोला	فتح خطاب العرض
Opened record	रिकॉर्ड खोला	فتح السجل
Opened resume	रिज़्यूमे खोला	فتح السيرة الذاتية
Opted out	बाहर हुए	انسحب
Or upload it (PDF, DOCX or TXT)	या इसे अपलोड करें (PDF, DOCX या TXT)	أو ارفعه (PDF أو DOCX أو TXT)
Outcome confirmed.	परिणाम की पुष्टि हुई।	تم تأكيد النتيجة.
Overdue	समय सीमा पार	متأخر
Own venture	अपना व्यवसाय	مشروع خاص
Paste the job description or upload the file.	जॉब डिस्क्रिप्शन पेस्ट करें या फ़ाइल अपलोड करें।	الصق الوصف الوظيفي أو ارفع الملف.
Percentage	प्रतिशत	نسبة مئوية
Placement	प्लेसमेंट	التوظيف
Placement %	प्लेसमेंट %	التوظيف %
Placement cell head	प्लेसमेंट सेल प्रमुख	رئيس خلية التوظيف
Placement cell, Dean and your programme director	प्लेसमेंट सेल, डीन और आपके प्रोग्राम निदेशक	خلية التوظيف والعميد ومدير برنامجك
Placement status	प्लेसमेंट स्थिति	حالة التوظيف
Plan after graduation	स्नातक के बाद की योजना	الخطة بعد التخرج
Plan after graduation *	स्नातक के बाद की योजना *	الخطة بعد التخرج *
Practice consistency	अभ्यास की नियमितता	انتظام التدريب
Previous	पिछला	السابق
Programme	प्रोग्राम	البرنامج
Programme and batch not set	प्रोग्राम और बैच तय नहीं	البرنامج والدفعة غير محددين
Programme and specialisation *	प्रोग्राम और विशेषज्ञता *	البرنامج والتخصص *
Programme director	प्रोग्राम निदेशक	مدير البرنامج
Programme not found.	प्रोग्राम नहीं मिला।	لم يتم العثور على البرنامج.
Programmes (none ticked: all)	प्रोग्राम (कोई न चुना: सभी)	البرامج (بدون تحديد: الكل)
Programmes and specialisations	प्रोग्राम और विशेषज्ञताएँ	البرامج والتخصصات
Readiness score	तैयारी स्कोर	درجة الجاهزية
Reason	कारण	السبب
Registered	पंजीकृत	مسجّل
Reminder sent and emailed.	रिमाइंडर भेजा और ईमेल किया गया।	أُرسل التذكير وأُرسل بالبريد.
Reminder sent. They see it when they sign in.	रिमाइंडर भेजा गया। साइन इन करने पर वे इसे देखेंगे।	أُرسل التذكير. سيرونه عند تسجيل الدخول.
Removed from shortlist	शॉर्टलिस्ट से हटाया	أزاله من القائمة المختصرة
Reopen job	नौकरी फिर से खोलें	إعادة فتح الوظيفة
Review and choose	देखें और चुनें	المراجعة والاختيار
Role	भूमिका	الدور
Roll number	रोल नंबर	الرقم الجامعي
Roll number or student ID *	रोल नंबर या छात्र ID *	الرقم الجامعي أو رقم الطالب *
Rules	नियम	القواعد
Rules saved.	नियम सहेजे गए।	تم حفظ القواعد.
Salary in reports	रिपोर्ट में वेतन	الراتب في التقارير
Save access	एक्सेस सहेजें	حفظ الوصول
Save and confirm	सहेजें और पुष्टि करें	الحفظ والتأكيد
Save and recalculate	सहेजें और फिर से गणना करें	الحفظ وإعادة الحساب
Save details	विवरण सहेजें	حفظ التفاصيل
Save job description	जॉब डिस्क्रिप्शन सहेजें	حفظ الوصف الوظيفي
Save note	नोट सहेजें	حفظ الملاحظة
Save outcome	परिणाम सहेजें	حفظ النتيجة
Save rules	नियम सहेजें	حفظ القواعد
Saved without names when a season is closed, so three-year figures stay complete after old accounts are deleted.	सीज़न बंद होने पर बिना नामों के सहेजा जाता है, ताकि पुराने खाते हटने के बाद भी तीन साल के आँकड़े पूरे रहें।	تُحفظ دون أسماء عند إغلاق الموسم، لتبقى أرقام السنوات الثلاث كاملة بعد حذف الحسابات القديمة.
Saved.	सहेजा गया।	تم الحفظ.
Saved. Your college will confirm it.	सहेजा गया। आपका कॉलेज इसकी पुष्टि करेगा।	تم الحفظ. ستؤكده كليتك.
Saved. Your college will confirm the details.	सहेजा गया। आपका कॉलेज विवरण की पुष्टि करेगा।	تم الحفظ. ستؤكد كليتك التفاصيل.
Saves this year's figures for every programme from the confirmed outcomes.	पुष्ट परिणामों से हर प्रोग्राम के इस साल के आँकड़े सहेजता है।	يحفظ أرقام هذا العام لكل برنامج من النتائج المؤكدة.
Scale	पैमाना	المقياس
Scores appear here once students start practising	छात्रों के अभ्यास शुरू करने पर स्कोर यहाँ दिखेंगे	تظهر الدرجات هنا عندما يبدأ الطلاب التدريب
Scores have not been calculated yet	स्कोर की अभी गणना नहीं हुई	لم تُحسب الدرجات بعد
Season saved.	सीज़न सहेजा गया।	تم حفظ الموسم.
Select again to delete	हटाने के लिए फिर से चुनें	اختر مرة أخرى للحذف
Select again to stop sharing	साझा करना बंद करने के लिए फिर से चुनें	اختر مرة أخرى لإيقاف المشاركة
Select again to switch off	बंद करने के लिए फिर से चुनें	اختر مرة أخرى للإيقاف
Send a reminder	रिमाइंडर भेजें	إرسال تذكير
Share your progress with your institute?	अपनी प्रगति अपने संस्थान के साथ साझा करें?	هل تشارك تقدمك مع مؤسستك؟
Shortlist	शॉर्टलिस्ट	القائمة المختصرة
Shortlisted	शॉर्टलिस्ट किए गए	في القائمة المختصرة
Staff access	स्टाफ़ एक्सेस	وصول الموظفين
Staff member not found.	स्टाफ़ सदस्य नहीं मिला।	لم يتم العثور على الموظف.
Staff sign in with their official college email. Switch someone off when they leave the role.	स्टाफ़ अपने आधिकारिक कॉलेज ईमेल से साइन इन करते हैं। किसी के भूमिका छोड़ने पर उसे बंद करें।	يسجّل الموظفون الدخول ببريد الكلية الرسمي. أوقف وصول من يترك منصبه.
Start year	प्रारंभ वर्ष	سنة البداية
Status	स्थिति	الحالة
Status must be confirmed or unconfirmed.	स्थिति पुष्ट या अपुष्ट होनी चाहिए।	يجب أن تكون الحالة مؤكدة أو غير مؤكدة.
Status must be open or closed.	स्थिति खुली या बंद होनी चाहिए।	يجب أن تكون الحالة مفتوحة أو مغلقة.
Status must be open, in progress or closed.	स्थिति खुली, प्रगति पर या बंद होनी चाहिए।	يجب أن تكون الحالة مفتوحة أو قيد التنفيذ أو مغلقة.
Still looking	अभी तलाश में	لا يزال يبحث
Students are added each night with the reason: no activity for 21 days, a score below 50, a drop of 10 points in 30 days, or not assessed 14 days after registering.	छात्र हर रात कारण के साथ जोड़े जाते हैं: 21 दिन तक कोई गतिविधि नहीं, 50 से कम स्कोर, 30 दिनों में 10 अंक की गिरावट, या पंजीकरण के 14 दिन बाद भी आकलन नहीं।	يُضاف الطلاب كل ليلة مع السبب: لا نشاط لمدة 21 يومًا، أو درجة أقل من 50، أو انخفاض 10 نقاط خلال 30 يومًا، أو عدم التقييم بعد 14 يومًا من التسجيل.
Students pick from this list, so every report counts each course once.	छात्र इसी सूची से चुनते हैं, ताकि हर रिपोर्ट हर कोर्स को एक बार गिने।	يختار الطلاب من هذه القائمة، فتحسب كل التقارير كل مقرر مرة واحدة.
Switch off	बंद करें	إيقاف
Switched off	बंद किया गया	موقوف
Switched off staff	स्टाफ़ बंद किया	أوقف موظفًا
Thank you. You now share your progress with your college.	धन्यवाद। अब आप अपनी प्रगति अपने कॉलेज के साथ साझा करते हैं।	شكرًا. أنت تشارك تقدمك الآن مع كليتك.
The Improving cut-off must be below the Job Ready cut-off.	सुधार वाला कट-ऑफ़ नौकरी के लिए तैयार वाले कट-ऑफ़ से कम होना चाहिए।	يجب أن يكون حد "في تحسّن" أقل من حد "جاهز للوظيفة".
The file is no longer available.	फ़ाइल अब उपलब्ध नहीं है।	الملف لم يعد متاحًا.
The letter is larger than 5 MB.	पत्र 5 MB से बड़ा है।	الخطاب أكبر من 5 ميغابايت.
The offer must be accepted, with a joining date, before the student counts as placed.	छात्र को प्लेस्ड गिनने से पहले ऑफ़र जॉइनिंग तारीख के साथ स्वीकार होना चाहिए।	يجب قبول العرض مع تاريخ الالتحاق قبل احتساب الطالب موظَّفًا.
The resume is shown once the student agrees to the updated sharing wording.	छात्र के नई साझा करने की शर्तों से सहमत होने पर रिज़्यूमे दिखेगा।	تظهر السيرة الذاتية بعد موافقة الطالب على صيغة المشاركة المحدّثة.
The student has not entered academic details yet.	छात्र ने अभी शैक्षणिक विवरण नहीं भरे हैं।	لم يُدخل الطالب التفاصيل الأكاديمية بعد.
The student has not entered these yet	छात्र ने अभी ये नहीं भरे हैं	لم يُدخلها الطالب بعد
They will not see:	वे नहीं देखेंगे:	لن يروا:
They will see:	वे देखेंगे:	سيرون:
This batch belongs to another programme.	यह बैच दूसरे प्रोग्राम का है।	هذه الدفعة تتبع برنامجًا آخر.
This file is larger than 2 MB.	यह फ़ाइल 2 MB से बड़ी है।	هذا الملف أكبر من 2 ميغابايت.
This link has expired. Open the record again.	यह लिंक समाप्त हो गया है। रिकॉर्ड फिर से खोलें।	انتهت صلاحية هذا الرابط. افتح السجل مرة أخرى.
This student agreed to share scores only. The resume is shown after they agree to the updated wording.	इस छात्र ने केवल स्कोर साझा करने की सहमति दी है। नई शर्तों से सहमत होने के बाद रिज़्यूमे दिखेगा।	وافق هذا الطالب على مشاركة الدرجات فقط. تظهر السيرة الذاتية بعد موافقته على الصيغة المحدّثة.
This student already has an open follow-up.	इस छात्र का पहले से एक खुला फ़ॉलो-अप है।	لدى هذا الطالب متابعة مفتوحة بالفعل.
This student has not uploaded a resume yet.	इस छात्र ने अभी रिज़्यूमे अपलोड नहीं किया है।	لم يرفع هذا الطالب سيرة ذاتية بعد.
This student is already on the list for this reason.	यह छात्र इस कारण से पहले से सूची में है।	هذا الطالب في القائمة لهذا السبب بالفعل.
This student is not eligible for this job.	यह छात्र इस नौकरी के लिए पात्र नहीं है।	هذا الطالب غير مؤهل لهذه الوظيفة.
This student was reminded recently. Try again later.	इस छात्र को हाल ही में याद दिलाया गया था। बाद में फिर कोशिश करें।	تم تذكير هذا الطالب مؤخرًا. حاول لاحقًا.
Tick the box to agree, or choose Not now.	सहमत होने के लिए बॉक्स चुनें, या अभी नहीं चुनें।	ضع علامة في المربع للموافقة، أو اختر ليس الآن.
Today	आज	اليوم
Undid offer confirmation	ऑफ़र की पुष्टि वापस ली	ألغى تأكيد العرض
Undo confirm	पुष्टि वापस लें	إلغاء التأكيد
Upload	अपलोड करें	رفع
Upload a CSV file (in Excel: File, Save as, CSV).	CSV फ़ाइल अपलोड करें (Excel में: File, Save as, CSV)।	ارفع ملف CSV (في Excel: ملف، حفظ باسم، CSV).
Upload list	सूची अपलोड करें	رفع القائمة
Upload the offer or admission letter as PDF, PNG or JPG.	ऑफ़र या प्रवेश पत्र PDF, PNG या JPG के रूप में अपलोड करें।	ارفع خطاب العرض أو القبول بصيغة PDF أو PNG أو JPG.
Upload the student list	छात्र सूची अपलोड करें	رفع قائمة الطلاب
Uploaded earlier years	पिछले वर्ष अपलोड किए	رفع السنوات السابقة
Uploaded student list	छात्र सूची अपलोड की	رفع قائمة الطلاب
Use Kairoz starting point	Kairoz का शुरुआती मान इस्तेमाल करें	استخدام نقطة بداية Kairoz
Use a closing date like 2027-01-31.	2027-01-31 जैसी अंतिम तारीख लिखें।	استخدم تاريخ إغلاق مثل 2027-01-31.
Use a due date like 2027-01-31.	2027-01-31 जैसी नियत तारीख लिखें।	استخدم موعدًا مثل 2027-01-31.
Use again	फिर से इस्तेमाल करें	الاستخدام مجددًا
Variable pay	वेरिएबल वेतन	الراتب المتغير
Viewing as	इस रूप में देख रहे हैं	العرض بصفة
Waiting for an answer	जवाब की प्रतीक्षा	بانتظار الرد
Waiting for confirmation	पुष्टि की प्रतीक्षा	بانتظار التأكيد
Weights and cut-offs must be whole numbers.	वेटेज और कट-ऑफ़ पूर्ण संख्याएँ होनी चाहिए।	يجب أن تكون الأوزان والحدود أعدادًا صحيحة.
What	क्या	ماذا
Who	कौन	من
Who needs help this week	इस सप्ताह किसे मदद चाहिए	من يحتاج إلى مساعدة هذا الأسبوع
Who opened what	किसने क्या खोला	من فتح ماذا
Why	क्यों	السبب
Work experience (months)	कार्य अनुभव (महीने)	الخبرة العملية (بالأشهر)
Write the note first.	पहले नोट लिखें।	اكتب الملاحظة أولًا.
Write why this student needs help.	लिखें कि इस छात्र को मदद क्यों चाहिए।	اكتب لماذا يحتاج هذا الطالب إلى مساعدة.
Year	वर्ष	السنة
Yearly totals	वार्षिक योग	الإجماليات السنوية
Yes	हाँ	نعم
Yesterday	कल	أمس
You are not sharing with a college.	आप किसी कॉलेज के साथ साझा नहीं कर रहे।	أنت لا تشارك مع أي كلية.
You can only place students in your own programme.	आप छात्रों को केवल अपने प्रोग्राम में रख सकते हैं।	يمكنك وضع الطلاب في برنامجك فقط.
You can use Job Hunting Agent either way.	आप दोनों तरह से Job Hunting Agent इस्तेमाल कर सकते हैं।	يمكنك استخدام وكيل البحث عن عمل في الحالتين.
You cannot open this college.	आप यह कॉलेज नहीं खोल सकते।	لا يمكنك فتح هذه الكلية.
You share your progress with	आप अपनी प्रगति साझा करते हैं:	أنت تشارك تقدمك مع
You stopped sharing. Your college can no longer see your record.	आपने साझा करना बंद कर दिया। आपका कॉलेज अब आपका रिकॉर्ड नहीं देख सकता।	أوقفت المشاركة. لم تعد كليتك ترى سجلك.
Your college confirms these before they are used for shortlists.	शॉर्टलिस्ट में इस्तेमाल से पहले आपका कॉलेज इनकी पुष्टि करता है।	تؤكد كليتك هذه التفاصيل قبل استخدامها في القوائم المختصرة.
Your placement cell has confirmed your outcome. Ask them to change it.	आपकी प्लेसमेंट सेल ने आपके परिणाम की पुष्टि कर दी है। बदलने के लिए उनसे कहें।	أكدت خلية التوظيف نتيجتك. اطلب منهم تغييرها.
Your programme has not been set. Ask the placement cell head.	आपका प्रोग्राम तय नहीं किया गया है। प्लेसमेंट सेल प्रमुख से पूछें।	لم يُحدَّد برنامجك. اسأل رئيس خلية التوظيف.
Your role cannot do this.	आपकी भूमिका यह नहीं कर सकती।	لا يمكن لدورك القيام بهذا.
Your weakest part is	आपका सबसे कमज़ोर हिस्सा है	أضعف جزء لديك هو
for institutions, by Kairoz	संस्थानों के लिए, Kairoz द्वारा	للمؤسسات، من Kairoz
has updated what it asks to see.	ने बदल दिया है कि वह क्या देखना चाहता है।	حدّثت ما تطلب الاطلاع عليه.
placed plus higher studies is more than graduating	प्लेस्ड और उच्च शिक्षा मिलाकर स्नातक होने वालों से अधिक हैं	مجموع الموظَّفين والدراسات العليا أكبر من عدد المتخرجين
resume, academic details, test and interview scores, readiness level and placement status.	रिज़्यूमे, शैक्षणिक विवरण, टेस्ट और इंटरव्यू स्कोर, तैयारी स्तर और प्लेसमेंट स्थिति।	السيرة الذاتية والتفاصيل الأكاديمية ودرجات الاختبارات والمقابلات ومستوى الجاهزية وحالة التوظيف.
would like to support your placement and asks you to share your progress.	आपके प्लेसमेंट में मदद करना चाहता है और आपसे प्रगति साझा करने को कहता है।	تودّ دعم توظيفك وتطلب منك مشاركة تقدمك.
year, graduating, placed and higher studies are needed	वर्ष, स्नातक होने वाले, प्लेस्ड और उच्च शिक्षा ज़रूरी हैं	السنة والمتخرجون والموظَّفون والدراسات العليا مطلوبة
your interview answers or the jobs you apply to outside campus drives.	आपके इंटरव्यू उत्तर या कैंपस ड्राइव के बाहर की नौकरियाँ जिनके लिए आप आवेदन करते हैं।	إجابات مقابلاتك أو الوظائف التي تتقدم لها خارج حملات الحرم الجامعي.
Job descriptions	जॉब डिस्क्रिप्शन	الأوصاف الوظيفية
Reports	रिपोर्ट	التقارير
Settings	सेटिंग्स	الإعدادات
College sharing	कॉलेज के साथ साझा करना	المشاركة مع الكلية
Student record	छात्र रिकॉर्ड	سجل الطالب
Admin	एडमिन	المسؤول
Admin sign in	एडमिन साइन इन	تسجيل دخول المسؤول
For Kairoz admins only. We'll email you a 6-digit code.	केवल Kairoz एडमिन के लिए। हम आपको 6 अंकों का कोड ईमेल करेंगे।	لمسؤولي Kairoz فقط. سنرسل إليك رمزًا من 6 أرقام.
Manage who uses Job Hunting Agent.	तय करें कि Job Hunting Agent कौन इस्तेमाल करे।	تحكّم في من يستخدم وكيل البحث عن عمل.
Approve requests, open or close sign-in, and see everyone's details.	अनुरोध स्वीकृत करें, साइन इन खोलें या बंद करें, और सबकी जानकारी देखें।	وافق على الطلبات، وافتح تسجيل الدخول أو أغلقه، واطّلع على تفاصيل الجميع.
Approve or reject people waiting to sign in.	साइन इन की प्रतीक्षा कर रहे लोगों को स्वीकृत या अस्वीकार करें।	وافق على المنتظرين لتسجيل الدخول أو ارفضهم.
Kairoz only, or open to everyone, with one button.	एक बटन से केवल Kairoz, या सभी के लिए खुला।	Kairoz فقط أو مفتوح للجميع، بزر واحد.
The details everyone filled in, with an Excel download.	सबकी भरी हुई जानकारी, Excel डाउनलोड के साथ।	التفاصيل التي ملأها الجميع، مع تنزيل Excel.
This sign-in is only for Kairoz admins. Use Student or teacher to sign in.	यह साइन इन केवल Kairoz एडमिन के लिए है। साइन इन के लिए छात्र या शिक्षक चुनें।	تسجيل الدخول هذا لمسؤولي Kairoz فقط. استخدم طالب أو معلم لتسجيل الدخول.
Removed access	हटाया गया एक्सेस	الوصول المُزال
People an admin took access away from. They stay out, even with an account, until you allow them again.	जिन लोगों का एक्सेस एडमिन ने हटाया। खाता होने पर भी वे तब तक बाहर रहेंगे जब तक आप दोबारा अनुमति न दें।	أشخاص أزال مسؤول وصولهم. يبقون خارجًا حتى مع وجود حساب، إلى أن تسمح لهم مجددًا.
Allow again	फिर से अनुमति दें	السماح مجددًا
Remove access	एक्सेस हटाएँ	إزالة الوصول
Removed	हटाया गया	أُزيل
Has an account	खाता है	لديه حساب
They can sign in again.	वे फिर से साइन इन कर सकते हैं।	يمكنهم تسجيل الدخول مجددًا.
Access removed. They are signed out on their next click.	एक्सेस हटाया गया। अगले क्लिक पर वे साइन आउट हो जाएँगे।	أُزيل الوصول. سيُسجَّل خروجهم عند النقرة التالية.
Kairoz only: Kairoz emails, people who already have an account and the people you approve below can sign in. New emails have to request access.	केवल Kairoz: Kairoz ईमेल, जिनका पहले से खाता है और नीचे आपके स्वीकृत लोग साइन इन कर सकते हैं। नए ईमेल को एक्सेस का अनुरोध करना होगा।	Kairoz فقط: يمكن لبريد Kairoz ومن لديهم حساب بالفعل ومن توافق عليهم أدناه تسجيل الدخول. على العناوين الجديدة طلب الوصول.
Admins and always-allowed emails are set in the app settings, not here.	एडमिन और हमेशा अनुमति वाले ईमेल ऐप सेटिंग्स में तय होते हैं, यहाँ नहीं।	يُحدَّد المسؤولون والعناوين المسموح بها دائمًا في إعدادات التطبيق، لا هنا.
This person's access was not removed.	इस व्यक्ति का एक्सेस हटाया नहीं गया था।	لم يُزل وصول هذا الشخص.
Student or teacher	छात्र या शिक्षक	طالب أو معلم
Placement team sign in	प्लेसमेंट टीम साइन इन	تسجيل دخول فريق التوظيف
Use your official college email. We'll email you a 6-digit code.	अपने कॉलेज का आधिकारिक ईमेल इस्तेमाल करें। हम आपको 6 अंकों का कोड ईमेल करेंगे।	استخدم بريد كليتك الرسمي. سنرسل إليك رمزًا من 6 أرقام.
New placement team? Request an account	नई प्लेसमेंट टीम? खाते का अनुरोध करें	فريق توظيف جديد؟ اطلب حسابًا
Run your college's placement drive.	अपने कॉलेज का प्लेसमेंट अभियान चलाएँ।	أدِر حملة التوظيف في كليتك.
Invite your students, follow their progress and see who is ready for each opening.	अपने छात्रों को आमंत्रित करें, उनकी प्रगति देखें और जानें कि हर अवसर के लिए कौन तैयार है।	ادعُ طلابك وتابع تقدمهم واعرف من هو جاهز لكل فرصة.
Add your students by email, batch and course.	ईमेल, बैच और कोर्स के साथ अपने छात्र जोड़ें।	أضف طلابك بالبريد الإلكتروني والدفعة والمقرر.
Compare by batch	बैच के अनुसार तुलना करें	المقارنة حسب الدفعة
Resume scores, practice and readiness for each batch.	हर बैच के रिज़्यूमे स्कोर, अभ्यास और तैयारी।	درجات السير الذاتية والتدريب والجاهزية لكل دفعة.
Send an opening to a batch and see who is ready for it.	किसी बैच को अवसर भेजें और देखें कि कौन तैयार है।	أرسل فرصة إلى دفعة واعرف من هو جاهز لها.
Choose how to sign in	साइन इन का तरीका चुनें	اختر طريقة تسجيل الدخول
Student	छात्र	طالب
Pending	लंबित	قيد الانتظار
Search requests	अनुरोध खोजें	البحث في الطلبات
History	इतिहास	السجل
Move to rejected	अस्वीकृत में डालें	نقل إلى المرفوضة
Reason (optional)	कारण (वैकल्पिक)	السبب (اختياري)
Cancel	रद्द करें	إلغاء
No approved requests yet.	अभी कोई स्वीकृत अनुरोध नहीं।	لا توجد طلبات موافق عليها بعد.
No rejected requests.	कोई अस्वीकृत अनुरोध नहीं।	لا توجد طلبات مرفوضة.
Requested	अनुरोध किया	طُلب
Request updated	अनुरोध अपडेट हुआ	تم تحديث الطلب
Access removed	एक्सेस हटाया गया	تمت إزالة الوصول
This removes their access; they are signed out on their next click.	इससे उनका एक्सेस हट जाएगा; अगले क्लिक पर वे साइन आउट हो जाएँगे।	سيؤدي هذا إلى إزالة وصولهم، وسيُسجَّل خروجهم عند النقرة التالية.
This request is already in that list. Refresh the page.	यह अनुरोध पहले से उसी सूची में है। पेज रीफ़्रेश करें।	هذا الطلب موجود بالفعل في تلك القائمة. حدّث الصفحة.
Rejected. They have been emailed.	अस्वीकृत। उन्हें ईमेल भेज दिया गया है।	تم الرفض. أُرسل إليهم بريد إلكتروني.
Teacher	शिक्षक	معلم
Placement staff	प्लेसमेंट स्टाफ़	موظفو التوظيف
Choose student, teacher or placement staff.	छात्र, शिक्षक या प्लेसमेंट स्टाफ़ चुनें।	اختر طالبًا أو معلمًا أو موظف توظيف.
Enter your institution name.	अपने संस्थान का नाम लिखें।	أدخل اسم مؤسستك.
Remove	हटाएँ	إزالة
Domain	डोमेन	النطاق
Rejected.	अस्वीकृत।	تم الرفض.
Batch / department	बैच / विभाग	الدفعة / القسم
Course / subject	कोर्स / विषय	المقرر / المادة
Specialisation / experience	विशेषज्ञता / अनुभव	التخصص / الخبرة
Choose email or domain.	ईमेल या डोमेन चुनें।	اختر بريدًا إلكترونيًا أو نطاقًا.
Choose student or teacher.	छात्र या शिक्षक चुनें।	اختر طالبًا أو معلمًا.
Choose whether you are a student or a teacher.	चुनें कि आप छात्र हैं या शिक्षक।	اختر ما إذا كنت طالبًا أو معلمًا.
College or organisation	कॉलेज या संस्था	الكلية أو المؤسسة
Details not filled	जानकारी नहीं भरी	لم تُملأ التفاصيل
Not filled	नहीं भरा	غير مملوء
Domain approved.	डोमेन स्वीकृत।	تمت الموافقة على النطاق.
Email approved.	ईमेल स्वीकृत।	تمت الموافقة على البريد الإلكتروني.
Enter CGPA as a number, for example 8.2.	CGPA संख्या में लिखें, जैसे 8.2।	أدخل المعدل التراكمي رقمًا، مثل 8.2.
Enter CGPA on a 10-point scale (0 to 10).	CGPA 10-अंक पैमाने पर लिखें (0 से 10)।	أدخل المعدل التراكمي على مقياس من 10 (من 0 إلى 10).
Enter a domain like college.edu.in.	college.edu.in जैसा डोमेन लिखें।	أدخل نطاقًا مثل college.edu.in.
Enter a mobile number with 10 digits (with +91 or your country code if you like).	10 अंकों का मोबाइल नंबर लिखें (चाहें तो +91 या अपने देश के कोड के साथ)।	أدخل رقم جوال من 10 أرقام (مع +91 أو رمز بلدك إن شئت).
Enter your college or organisation.	अपना कॉलेज या संस्था लिखें।	أدخل كليتك أو مؤسستك.
Enter your experience in years (0 to 60).	अपना अनुभव वर्षों में लिखें (0 से 60)।	أدخل خبرتك بالسنوات (من 0 إلى 60).
Enter your experience in years, for example 5.	अपना अनुभव वर्षों में लिखें, जैसे 5।	أدخل خبرتك بالسنوات، مثل 5.
Everyone	सभी	الجميع
Everyone who signed in	साइन इन करने वाले सभी	كل من سجّل الدخول
Everyone whose email ends with this domain can sign in, for example a college's own email domain.	जिनका ईमेल इस डोमेन पर खत्म होता है, वे सभी साइन इन कर सकते हैं, जैसे किसी कॉलेज का अपना ईमेल डोमेन।	يمكن لكل من ينتهي بريده بهذا النطاق تسجيل الدخول، مثل نطاق البريد الخاص بكلية.
Fill in your details first.	पहले अपनी जानकारी भरें।	املأ تفاصيلك أولًا.
Fill these in once to start using Job Hunting Agent. Only Kairoz admins see them; you can change them later on Privacy & my data.	Job Hunting Agent शुरू करने के लिए इन्हें एक बार भरें। इन्हें केवल Kairoz एडमिन देखते हैं; आप इन्हें बाद में गोपनीयता और मेरा डेटा पर बदल सकते हैं।	املأ هذه مرة واحدة لبدء استخدام وكيل البحث عن عمل. لا يراها إلا مسؤولو Kairoz، ويمكنك تغييرها لاحقًا من الخصوصية وبياناتي.
I am a	मैं हूँ	أنا
Invited by college	कॉलेज द्वारा आमंत्रित	مدعو من الكلية
Job Hunting Agent is open by approval for now. Kairoz checks every request; you get an email when it is decided.	Job Hunting Agent अभी स्वीकृति से खुला है। Kairoz हर अनुरोध देखता है; निर्णय होने पर आपको ईमेल मिलेगा।	وكيل البحث عن عمل متاح حاليًا بالموافقة. تراجع Kairoz كل طلب، وستصلك رسالة عند اتخاذ القرار.
Job Hunting Agent is open by approval for now. Request access and we will email you when it is approved.	Job Hunting Agent अभी स्वीकृति से खुला है। एक्सेस का अनुरोध करें, स्वीकृत होने पर हम आपको ईमेल करेंगे।	وكيل البحث عن عمل متاح حاليًا بالموافقة. اطلب الوصول وسنراسلك عند الموافقة.
Joined	जुड़े	انضم
Kairoz admin	Kairoz एडमिन	مسؤول Kairoz
Kairoz only	केवल Kairoz	Kairoz فقط
Kairoz only: Kairoz emails, the always-allowed emails and the people you approve below can sign in. Everyone else can request access.	केवल Kairoz: Kairoz ईमेल, हमेशा अनुमति वाले ईमेल और नीचे आपके स्वीकृत लोग साइन इन कर सकते हैं। बाकी सभी एक्सेस का अनुरोध कर सकते हैं।	Kairoz فقط: يمكن لبريد Kairoz والعناوين المسموح بها دائمًا ومن توافق عليهم أدناه تسجيل الدخول. ويمكن للآخرين طلب الوصول.
Kairoz staff	Kairoz स्टाफ़	فريق Kairoz
Mobile	मोबाइल	الجوال
Mobile number	मोबाइल नंबर	رقم الجوال
No access	एक्सेस नहीं	لا وصول
No access yet? Request access	अभी एक्सेस नहीं? एक्सेस का अनुरोध करें	ليس لديك وصول بعد؟ اطلب الوصول
Note (optional)	नोट (वैकल्पिक)	ملاحظة (اختياري)
Open sign-in	साइन इन खोलें	فتح تسجيل الدخول
Open sign-in to everyone	सभी के लिए साइन इन खोलें	فتح تسجيل الدخول للجميع
Open to everyone	सभी के लिए खुला	مفتوح للجميع
Open to everyone: any email can sign in.	सभी के लिए खुला: कोई भी ईमेल साइन इन कर सकता है।	مفتوح للجميع: يمكن لأي بريد تسجيل الدخول.
Optional, out of 10	वैकल्पिक, 10 में से	اختياري، من 10
People	लोग	الأشخاص
People who asked to use the tool. Approving lets that email sign in and sends them an email.	जिन लोगों ने टूल इस्तेमाल करने को कहा। स्वीकृत करने पर वह ईमेल साइन इन कर सकता है और उन्हें ईमेल जाता है।	أشخاص طلبوا استخدام الأداة. الموافقة تتيح لذلك البريد تسجيل الدخول وترسل إليهم رسالة.
Placement teams and students invited by an institution created on Institutions	संस्थान पेज पर बनाई गई संस्था द्वारा आमंत्रित प्लेसमेंट टीमें और छात्र	فرق التوظيف والطلاب المدعوون من مؤسسة أُنشئت في صفحة المؤسسات
Removed.	हटाया गया।	تمت الإزالة.
Request access	एक्सेस का अनुरोध करें	طلب الوصول
Request sent. Kairoz will email you when it is approved.	अनुरोध भेजा गया। स्वीकृत होने पर Kairoz आपको ईमेल करेगा।	أُرسل الطلب. ستراسلك Kairoz عند الموافقة.
Save and continue	सहेजें और आगे बढ़ें	حفظ ومتابعة
Search people	लोग खोजें	البحث عن أشخاص
Sending your request…	आपका अनुरोध भेजा जा रहा है…	جارٍ إرسال طلبك…
Sign-in is now Kairoz only.	साइन इन अब केवल Kairoz के लिए है।	تسجيل الدخول الآن لـ Kairoz فقط.
Sign-in is now open to everyone.	साइन इन अब सभी के लिए खुला है।	تسجيل الدخول مفتوح الآن للجميع.
Speciality or subject	विशेषज्ञता या विषय	التخصص أو المادة
Switch back to Kairoz only	फिर से केवल Kairoz करें	العودة إلى Kairoz فقط
Teacher or placement staff	शिक्षक या प्लेसमेंट स्टाफ़	معلم أو موظف توظيف
Teachers	शिक्षक	المعلمون
The details each person filled in. Only Kairoz admins see this page.	हर व्यक्ति द्वारा भरी गई जानकारी। यह पेज केवल Kairoz एडमिन देखते हैं।	التفاصيل التي ملأها كل شخص. لا يرى هذه الصفحة إلا مسؤولو Kairoz.
These people can sign in while the tool is Kairoz only.	टूल केवल Kairoz होने पर भी ये लोग साइन इन कर सकते हैं।	يمكن لهؤلاء تسجيل الدخول حين تكون الأداة لـ Kairoz فقط.
This email can already sign in. Go back to sign in and request your code.	यह ईमेल पहले से साइन इन कर सकता है। साइन इन पर वापस जाएँ और अपना कोड मँगाएँ।	يمكن لهذا البريد تسجيل الدخول بالفعل. ارجع إلى تسجيل الدخول واطلب رمزك.
This request was already decided.	इस अनुरोध पर पहले ही निर्णय हो चुका है।	تم البت في هذا الطلب بالفعل.
Unknown access mode.	अज्ञात एक्सेस मोड।	وضع وصول غير معروف.
Waiting	प्रतीक्षा में	قيد الانتظار
Who can sign in	कौन साइन इन कर सकता है	من يمكنه تسجيل الدخول
Your details could not be saved.	आपकी जानकारी सहेजी नहीं जा सकी।	تعذّر حفظ تفاصيلك.
Your request could not be sent.	आपका अनुरोध भेजा नहीं जा सका।	تعذّر إرسال طلبك.
Edit your details	अपनी जानकारी बदलें	تعديل تفاصيلك
No requests waiting.	कोई अनुरोध प्रतीक्षा में नहीं।	لا توجد طلبات في الانتظار.
Nobody matches.	कोई मेल नहीं खाता।	لا يوجد تطابق.
None yet.	अभी कोई नहीं।	لا شيء بعد.
Name, mobile and your course or subject, as you gave them when you started. Only Kairoz admins see them.	नाम, मोबाइल और आपका कोर्स या विषय, जैसा आपने शुरुआत में दिया था। इन्हें केवल Kairoz एडमिन देखते हैं।	الاسم والجوال ومقررك أو مادتك كما أدخلتها عند البدء. لا يراها إلا مسؤولو Kairoz.
Your details:	आपकी जानकारी:	تفاصيلك:
Enter a phone number: +91 and the 10-digit number.	फ़ोन नंबर दर्ज करें: +91 और 10 अंकों का नंबर।	أدخل رقم الهاتف: ‎+91 ثم الرقم المكوّن من 10 أرقام.
Run history	रन इतिहास	سجل التشغيل
New search	नई खोज	بحث جديد
Start a new search	नई खोज शुरू करें	ابدأ بحثًا جديدًا
Every run on this account, newest first. Open one to see its results again.	इस खाते के सभी रन, नए पहले। किसी एक को खोलकर उसके नतीजे फिर देखें।	كل عمليات التشغيل في هذا الحساب، الأحدث أولًا. افتح أيًا منها لترى نتائجه مرة أخرى.
Open results	नतीजे खोलें	افتح النتائج
Use these details	ये विवरण इस्तेमाल करें	استخدم هذه التفاصيل
Run	रन	تشغيل
On screen now	अभी स्क्रीन पर	المعروض الآن
Name not given	नाम नहीं दिया गया	لم يُذكر الاسم
Fresher	फ्रेशर	حديث التخرج
Show more	और दिखाएँ	عرض المزيد
No runs yet	अभी कोई रन नहीं	لا توجد عمليات تشغيل بعد
Upload a resume on Run & profile and run the agent.	रन और प्रोफ़ाइल पर रिज़्यूमे अपलोड करें और एजेंट चलाएँ।	ارفع سيرة ذاتية في صفحة التشغيل والملف الشخصي وشغّل الوكيل.
Go to Run & profile	रन और प्रोफ़ाइल पर जाएँ	انتقل إلى التشغيل والملف الشخصي
Runs for	किसके लिए चलता है	يعمل لـ
Saved profile	सहेजी गई प्रोफ़ाइल	الملف المحفوظ
New search: upload a resume on Run & profile. Your earlier runs are in Run history.	नई खोज: रन और प्रोफ़ाइल पर रिज़्यूमे अपलोड करें। आपके पिछले रन रन इतिहास में हैं।	بحث جديد: ارفع سيرة ذاتية في صفحة التشغيل والملف الشخصي. عمليات التشغيل السابقة في سجل التشغيل.
Run once now, or schedule a daily run. To run someone else's resume, start a new search first.	अभी एक बार चलाएँ, या रोज़ का रन तय करें। किसी और का रिज़्यूमे चलाने के लिए पहले नई खोज शुरू करें।	شغّل مرة الآن أو جدول تشغيلًا يوميًا. لتشغيل سيرة ذاتية لشخص آخر، ابدأ بحثًا جديدًا أولًا.
Showing results for	इनके नतीजे दिखाए जा रहे हैं:	عرض نتائج
Daily run is on for	रोज़ का रन इनके लिए चालू है:	التشغيل اليومي مفعّل لـ
Job Hunting Agent: start a new search	जॉब हंटिंग एजेंट: नई खोज शुरू करें	وكيل البحث عن عمل: ابدأ بحثًا جديدًا
No answers recorded	कोई उत्तर दर्ज नहीं हुआ	لم تُسجَّل أي إجابات
Edit cover letter	कवर लेटर संपादित करें	تعديل خطاب التقديم
Edit the letter	पत्र संपादित करें	تعديل الخطاب
Written from the resume for this job.	इस नौकरी के रिज़्यूमे से लिखा गया।	مكتوب من السيرة الذاتية لهذه الوظيفة.
Preparing…	तैयार हो रहा है…	جارٍ التحضير…
Could not create the cover letter.	कवर लेटर नहीं बन सका।	تعذّر إنشاء خطاب التقديم.
Choose a job first.	पहले कोई नौकरी चुनें।	اختر وظيفة أولًا.
The cover letter could not be written right now. Try again in a minute.	कवर लेटर अभी नहीं लिखा जा सका। एक मिनट में फिर कोशिश करें।	تعذّرت كتابة خطاب التقديم الآن. حاول مرة أخرى بعد دقيقة.
Continue	जारी रखें	متابعة
Options	विकल्प	الخيارات
Your coach	आपका कोच	مدربك
Show my plan	मेरी योजना दिखाएँ	اعرض خطتي
Writing and review help	लेखन और समीक्षा सहायता	المساعدة في الكتابة والمراجعة
Write cover letters and review my practice for me	मेरे लिए कवर लेटर लिखें और मेरे अभ्यास की समीक्षा करें	اكتب خطابات التقديم وراجع تدريبي
Turned on.	चालू किया गया।	تم التشغيل.
Turned off.	बंद किया गया।	تم الإيقاف.
Name, if you know it	नाम, अगर आप जानते हैं	الاسم إن كنت تعرفه
Anything the letter should mention that is not in your CV	कोई भी बात जो पत्र में होनी चाहिए पर आपके CV में नहीं है	أي شيء يجب أن يذكره الخطاب وليس في سيرتك الذاتية
Add facts about the company	कंपनी के बारे में तथ्य जोड़ें	أضف معلومات عن الشركة
How your CV matches this job	आपका CV इस नौकरी से कैसे मेल खाता है	مدى تطابق سيرتك الذاتية مع هذه الوظيفة
Check key facts on the company's website.	कंपनी की वेबसाइट पर मुख्य तथ्य जाँचें।	تحقق من المعلومات المهمة على موقع الشركة.
Review of your mistakes	आपकी गलतियों की समीक्षा	مراجعة أخطائك
Why each answer was wrong and what to revise.	हर उत्तर क्यों गलत था और क्या दोहराना है।	لماذا كانت كل إجابة خاطئة وما الذي تراجعه.
Review my mistakes	मेरी गलतियों की समीक्षा करें	راجع أخطائي
The review is unavailable right now.	समीक्षा अभी उपलब्ध नहीं है।	المراجعة غير متاحة الآن.
The review is unavailable right now. Try again in a minute.	समीक्षा अभी उपलब्ध नहीं है। एक मिनट में फिर कोशिश करें।	المراجعة غير متاحة الآن. حاول مرة أخرى بعد دقيقة.
Your coach note is unavailable right now. Try again in a minute.	आपका कोच नोट अभी उपलब्ध नहीं है। एक मिनट में फिर कोशिश करें।	ملاحظة مدربك غير متاحة الآن. حاول مرة أخرى بعد دقيقة.
Company websites	कंपनी वेबसाइटें	مواقع الشركات
Cover letters are not available yet.	कवर लेटर अभी उपलब्ध नहीं हैं।	خطابات التقديم غير متاحة بعد.
Not available on this site yet.	इस साइट पर अभी उपलब्ध नहीं है।	غير متاح على هذا الموقع بعد.
This feature is not available yet.	यह सुविधा अभी उपलब्ध नहीं है।	هذه الميزة غير متاحة بعد.
Turn on writing and review help on Privacy & my data first.	पहले गोपनीयता और मेरा डेटा पर लेखन और समीक्षा सहायता चालू करें।	فعّل المساعدة في الكتابة والمراجعة من صفحة الخصوصية وبياناتي أولًا.
Writing and review help:	लेखन और समीक्षा सहायता:	المساعدة في الكتابة والمراجعة:
when you ask for a cover letter, a review or a coaching note, the text it needs (resume, answers, scores) is processed by our service providers, who do not keep it. You can turn this off below.	जब आप कवर लेटर, समीक्षा या कोचिंग नोट माँगते हैं, तो उसके लिए ज़रूरी टेक्स्ट (रिज़्यूमे, उत्तर, स्कोर) हमारे सेवा प्रदाता प्रोसेस करते हैं, जो उसे नहीं रखते। आप इसे नीचे बंद कर सकते हैं।	عندما تطلب خطاب تقديم أو مراجعة أو ملاحظة تدريب، يعالج مزودو الخدمة لدينا النص اللازم (السيرة الذاتية والإجابات والدرجات) ولا يحتفظون به. يمكنك إيقاف ذلك أدناه.
"""

# (English regex, Hindi template, Arabic template). $1 = captured value,
# translated when it is itself interface text; $L1 = a translated list.
PATTERNS = [
    (r"Your request for (.+) was sent and is waiting for review\. You get an email when it is decided; then sign in on Placement team with the same email\.",
     "$1 के लिए आपका अनुरोध भेजा गया है और समीक्षा की प्रतीक्षा में है। निर्णय होने पर आपको ईमेल मिलेगा; फिर उसी ईमेल से प्लेसमेंट टीम पर साइन इन करें।",
     "أُرسل طلبك لـ $1 وهو بانتظار المراجعة. ستصلك رسالة عند اتخاذ القرار، ثم سجّل الدخول من فريق التوظيف بالبريد نفسه."),
    (r"You are signed in as (.+)\. This email becomes the placement team's sign-in\.",
     "आप $1 के रूप में साइन इन हैं। यही ईमेल प्लेसमेंट टीम का साइन-इन बनेगा।", "أنت مسجّل الدخول باسم $1. يصبح هذا البريد بريد تسجيل دخول فريق التوظيف."),
    (r"(\d+) of (\d+) students are ready for placement", "$2 में से $1 छात्र प्लेसमेंट के लिए तैयार हैं", "$1 من أصل $2 طالبًا جاهزون للتوظيف"),
    (r"Updated last night at (.+)", "पिछली रात $1 बजे अपडेट हुआ", "حُدّث الليلة الماضية الساعة $1"),
    (r"Updated today at (.+)", "आज $1 बजे अपडेट हुआ", "حُدّث اليوم الساعة $1"),
    (r"Updated (.+) at (.+)", "$1 को $2 बजे अपडेट हुआ", "حُدّث في $1 الساعة $2"),
    (r"(\d+) invited students? (?:has|have) not agreed to share\.", "$1 आमंत्रित छात्रों ने साझा करने की सहमति नहीं दी है।", "$1 من الطلاب المدعوين لم يوافقوا على المشاركة."),
    (r"See all (\d+)", "सभी $1 देखें", "عرض الكل ($1)"),
    (r"(\d+) eligible", "$1 पात्र", "$1 مؤهلون"),
    (r"(\d+) eligible students?", "$1 पात्र छात्र", "$1 طالبًا مؤهلًا"),
    (r"(\d+) students? (?:is|are) not eligible", "$1 छात्र पात्र नहीं हैं", "$1 طالبًا غير مؤهلين"),
    (r"(\d+) shortlisted", "$1 शॉर्टलिस्ट", "$1 في القائمة المختصرة"),
    (r"(\d+) students?", "$1 छात्र", "$1 طالبًا"),
    (r"(\d+) days ago", "$1 दिन पहले", "قبل $1 يومًا"),
    (r"Score is (\d+)", "स्कोर $1 है", "الدرجة $1"),
    (r"No activity for (\d+) days", "$1 दिनों से कोई गतिविधि नहीं", "لا نشاط منذ $1 يومًا"),
    (r"Score fell (\d+) points in (\d+) days", "$2 दिनों में स्कोर $1 अंक गिरा", "انخفضت الدرجة $1 نقطة خلال $2 يومًا"),
    (r"Registered (\d+) days ago, not assessed", "$1 दिन पहले पंजीकृत, आकलन नहीं हुआ", "مسجّل منذ $1 يومًا، لم يُقيَّم"),
    (r"Can view students of (.+) only", "केवल $1 के छात्रों को देख सकते हैं", "يمكنه عرض طلاب $1 فقط"),
    (r"Confirmed by (.+) on (.+)", "$1 द्वारा $2 को पुष्टि", "أكّده $1 في $2"),
    (r"Page (\d+) of (\d+)", "पृष्ठ $1 / $2", "الصفحة $1 من $2"),
    (r"Weakest part: (.+)\.", "सबसे कमज़ोर हिस्सा: $1।", "أضعف جزء: $1."),
    (r"(\d+)% of the score", "स्कोर का $1%", "$1% من الدرجة"),
    (r"Worked out with (.+)'s settings\.", "$1 की सेटिंग्स से गणना की गई।", "محسوبة بإعدادات $1."),
    (r"Everyone who already has an account: (\d+) people", "जिनका पहले से खाता है: $1 लोग", "كل من لديه حساب بالفعل: $1 أشخاص"),
    (r"Removed by (.+), (.+)", "$1 द्वारा हटाया गया, $2", "أزاله $1، $2"),
    (r"Approved by (.+), (.+)", "$1 द्वारा स्वीकृत, $2", "وافق عليه $1، $2"),
    (r"Rejected by (.+), (.+)", "$1 द्वारा अस्वीकृत, $2", "رفضه $1، $2"),
    (r"Requested (.+)", "अनुरोध किया $1", "طُلب $1"),
    (r"Reason: (.+)", "कारण: $1", "السبب: $1"),
    (r"Last changed by (.+), (.+)\.", "अंतिम बदलाव $1 द्वारा, $2।", "آخر تغيير بواسطة $1، $2."),
    (r"Added by (.+), (.+)", "$1 द्वारा जोड़ा गया, $2", "أضافه $1، $2"),
    (r"Access request #(\d+)", "एक्सेस अनुरोध #$1", "طلب الوصول #$1"),
    (r"Every email ending with (.+) \(admins\)", "$1 पर खत्म होने वाला हर ईमेल (एडमिन)", "كل بريد ينتهي بـ $1 (مسؤولون)"),
    (r"(.+) \(allowed, not an admin\)", "$1 (अनुमति, एडमिन नहीं)", "$1 (مسموح، ليس مسؤولًا)"),
    (r"(.+@.+) \(admin\)", "$1 (एडमिन)", "$1 (مسؤول)"),
    (r"(.+) · decided by (.+)", "$1 · निर्णय $2 द्वारा", "$1 · قرّر $2"),
    (r"(\d+) people", "$1 लोग", "$1 أشخاص"),
    (r"1 person", "1 व्यक्ति", "شخص واحد"),
    (r"(.+) · ATS score (\d+) · (\d+) job leads", "$1 · ATS स्कोर $2 · $3 नौकरी लीड", "$1 · درجة ATS $2 · $3 فرص عمل"),
    (r"Your daily run for (.+) finished (.+) with (\d+) job leads\.", "$1 के लिए आपका रोज़ का रन $2 को $3 नौकरी लीड के साथ पूरा हुआ।", "انتهى تشغيلك اليومي لـ $1 في $2 مع $3 فرص عمل."),
    (r"Your daily run finished (.+) with (\d+) job leads\.", "आपका रोज़ का रन $1 को $2 नौकरी लीड के साथ पूरा हुआ।", "انتهى تشغيلك اليومي في $1 مع $2 فرص عمل."),
    (r"(\d+) words", "$1 शब्द", "$1 كلمة"),
    (r"Signed in as (.+)", "$1 के रूप में साइन इन", "تم تسجيل الدخول باسم $1"),
    (r"Good morning, (.+)", "सुप्रभात, $1", "صباح الخير، $1"),
    (r"Good afternoon, (.+)", "नमस्कार, $1", "مساء الخير، $1"),
    (r"Good evening, (.+)", "शुभ संध्या, $1", "مساء الخير، $1"),
    (r"just now", "अभी", "الآن"),
    (r"(\d+) min ago", "$1 मिनट पहले", "قبل $1 دقيقة"),
    (r"(\d+) h ago", "$1 घंटे पहले", "قبل $1 ساعة"),
    (r"(\d+) days? ago", "$1 दिन पहले", "قبل $1 يوم"),
    (r"Your last run (.+?) found (\d+) job leads, (\d+) of them strong matches\.",
     "आपके पिछले रन ($1) में $2 जॉब लीड्स मिलीं, जिनमें $3 मज़बूत मिलान हैं।",
     "وجد آخر تشغيل لك ($1) $2 فرصة عمل، منها $3 تطابقات قوية."),
    (r"Your last run found (\d+) job leads, (\d+) of them strong matches\.",
     "आपके पिछले रन में $1 जॉब लीड्स मिलीं, जिनमें $2 मज़बूत मिलान हैं।",
     "وجد آخر تشغيل لك $1 فرصة عمل، منها $2 تطابقات قوية."),
    (r"Showing latest scheduled run from (.+)\.", "$1 का नवीनतम शेड्यूल्ड रन दिखाया जा रहा है।", "يُعرض آخر تشغيل مجدول من $1."),
    (r"ATS score (\d+) out of 100", "ATS स्कोर 100 में से $1", "درجة ATS ‏$1 من 100"),
    (r"Searching: (.+)", "खोज: $1", "البحث في: $1"),
    (r"(\d+) more job boards", "$1 और जॉब बोर्ड", "$1 مواقع وظائف أخرى"),
    (r"Saved resume: (.+)\. Choose a file only to replace it\.", "सेव किया रिज़्यूमे: $1। बदलने के लिए ही नई फ़ाइल चुनें।", "السيرة المحفوظة: $1. اختر ملفًا فقط لاستبدالها."),
    (r"Next run (.+)", "अगला रन $1", "التشغيل التالي $1"),
    (r"Runs daily at (.+) \((.+)\)\.", "हर दिन $1 बजे चलता है ($2)।", "يعمل يوميًا الساعة $1 ($2)."),
    (r"Raise your ATS score from (\d+)", "अपना ATS स्कोर $1 से बढ़ाएँ", "ارفع درجة ATS من $1"),
    (r"(\d+) specific improvements are ready\.", "$1 खास सुधार तैयार हैं।", "$1 تحسينات محددة جاهزة."),
    (r"Review (\d+) emails? waiting for your approval", "आपकी स्वीकृति की प्रतीक्षा में $1 ईमेल देखें", "راجع $1 رسائل بانتظار موافقتك"),
    (r"Practise for (.+)", "$1 के लिए अभ्यास करें", "تدرّب على $1"),
    (r"(.+): take a job-specific mock test\.", "$1: जॉब-विशेष मॉक टेस्ट दें।", "$1: خذ اختبارًا تجريبيًا خاصًا بالوظيفة."),
    (r"Showing (\d+) of (\d+) loaded leads \((\d+) found in this run\)\.", "लोड की गई $2 में से $1 लीड्स दिखाई जा रही हैं (इस रन में $3 मिलीं)।", "عرض $1 من $2 فرصة محمّلة ($3 وُجدت في هذا التشغيل)."),
    (r"Show more jobs \((\d+) remaining\)", "और नौकरियाँ दिखाएँ ($1 बाकी)", "عرض المزيد من الوظائف (متبقٍ $1)"),
    (r"Needs (\d+(?:\.\d+)?)-(\d+(?:\.\d+)?) yrs?", "$1-$2 वर्ष का अनुभव चाहिए", "تتطلب $1-$2 سنة"),
    (r"Needs (\d+) months\+", "$1+ महीने का अनुभव चाहिए", "تتطلب $1+ أشهر"),
    (r"Needs (\d+(?:\.\d+)?) yrs?\+", "$1+ वर्ष का अनुभव चाहिए", "تتطلب $1+ سنة"),
    (r"Needs (\d+(?:\.\d+)?)-(\d+) months", "$1-$2 महीने का अनुभव चाहिए", "تتطلب $1-$2 أشهر"),
    (r"Posted (.+)", "पोस्ट: $1", "نُشر: $1"),
    (r"Requires about (.+) years", "लगभग $1 वर्ष का अनुभव चाहिए", "تتطلب نحو $1 سنة"),
    (r"Link (.+)", "लिंक: $1", "الرابط: $1"),
    (r"unchecked", "जाँचा नहीं गया", "لم يُفحص"),
    (r"active", "सक्रिय", "نشط"),
    (r"(\d+)% \((.+)\)", "$1% ($2)", "$1% ($2)"),
    (r"(\d+) to (\d+)", "$1 से $2", "$1 إلى $2"),
    (r"Semantic provider: (.+)", "सिमेंटिक प्रदाता: $1", "مزوّد التحليل الدلالي: $1"),
    (r"not applicable", "लागू नहीं", "غير منطبق"),
    (r"(.+) profile", "$1 प्रोफ़ाइल", "ملف $1"),
    (r"Must-have skills found: (\d+)/(\d+)", "ज़रूरी कौशल मिले: $1/$2", "المهارات الأساسية الموجودة: $1/$2"),
    (r"Nice-to-have skills found: (\d+)/(\d+)", "अतिरिक्त कौशल मिले: $1/$2", "المهارات المرغوبة الموجودة: $1/$2"),
    (r"(.+) \((\d+(?:\.\d+)?)\+ years asked\)", "$1 ($2+ वर्ष माँगे गए)", "$1 (مطلوب $2+ سنة)"),
    (r"Degree asked: (.+) \((.+)\)", "माँगी गई डिग्री: $1 ($2)", "الشهادة المطلوبة: $1 ($2)"),
    (r"met", "पूरी", "مستوفاة"),
    (r"(\d+) page PDF, render and factual checks passed", "$1 पेज का PDF, रेंडर और तथ्य जाँच पास", "PDF من $1 صفحة، اجتاز فحص العرض والحقائق"),
    (r"\? page PDF, render and factual checks passed", "PDF, रेंडर और तथ्य जाँच पास", "PDF، اجتاز فحص العرض والحقائق"),
    (r"Validation needs review: (.+)", "सत्यापन की समीक्षा ज़रूरी: $1", "التحقق يحتاج إلى مراجعة: $1"),
    (r"Validation needs review", "सत्यापन की समीक्षा ज़रूरी", "التحقق يحتاج إلى مراجعة"),
    (r"Resume preparation failed: (.+)", "रिज़्यूमे तैयार करना विफल: $1", "فشل إعداد السيرة الذاتية: $1"),
    (r"Resume for (.+)", "$1 के लिए रिज़्यूमे", "سيرة ذاتية لـ $1"),
    (r"Supported by: (.+)", "प्रमाण: $1", "الدليل: $1"),
    (r"To (\S+), resume attached", "प्रति: $1, रिज़्यूमे संलग्न", "إلى: $1، السيرة مرفقة"),
    (r"To (\S+@\S+)", "प्रति: $1", "إلى: $1"),
    (r"Undo \((\d+)s\)", "पूर्ववत करें ($1 से.)", "تراجع ($1 ث)"),
    (r"Approved emails go out after (\d+) seconds unless you press Undo\. Today: (\d+) of (\d+) sent\. The same recruiter is not emailed twice within (\d+) days\.",
     "स्वीकृत ईमेल $1 सेकंड बाद भेजे जाते हैं, जब तक आप पूर्ववत न दबाएँ। आज: $3 में से $2 भेजे गए। एक ही रिक्रूटर को $4 दिनों में दो बार ईमेल नहीं किया जाता।",
     "تُرسل الرسائل المعتمدة بعد $1 ثانية ما لم تضغط تراجع. اليوم: أُرسل $2 من $3. لا يُراسل مسؤول التوظيف نفسه مرتين خلال $4 يومًا."),
    (r"Last scheduled run failed: (.+)", "पिछला शेड्यूल्ड रन विफल: $1", "فشل آخر تشغيل مجدول: $1"),
    (r"Latest (manual|scheduled) run: (.+), (\d+|n/a) jobs", "नवीनतम रन: $2, $3 नौकरियाँ", "آخر تشغيل: $2، $3 وظيفة"),
    (r"(\d+)s elapsed\. Usually under a minute; you can keep browsing\.", "$1 सेकंड बीते। आमतौर पर एक मिनट से कम; आप ब्राउज़ करते रह सकते हैं।", "مضت $1 ثانية. عادةً أقل من دقيقة؛ يمكنك مواصلة التصفح."),
    (r"Finished in (\d+)s\.", "$1 सेकंड में पूरा हुआ।", "اكتمل في $1 ثانية."),
    (r"Run complete: (\d+) job leads found\.", "रन पूरा: $1 जॉब लीड्स मिलीं।", "اكتمل التشغيل: وُجدت $1 فرصة عمل."),
    (r"Daily run scheduled for (.+)\.", "दैनिक रन $1 के लिए शेड्यूल किया गया।", "تمت جدولة التشغيل اليومي الساعة $1."),
    (r"(\d+) KB, ready to upload with the next run", "$1 KB, अगले रन के साथ अपलोड के लिए तैयार", "$1 كيلوبايت، جاهز للرفع مع التشغيل التالي"),
    (r"Fill in (.+)", "$1 भरें", "أدخل $1"),
    (r"Please fill in the required fields: (.+)\.", "कृपया ज़रूरी फ़ील्ड भरें: $L1।", "يرجى إكمال الحقول المطلوبة: $L1."),
    (r"Too many requests\. Please try again in about (\d+) minutes?\.", "बहुत ज़्यादा अनुरोध। कृपया लगभग $1 मिनट बाद फिर कोशिश करें।", "طلبات كثيرة جدًا. يرجى المحاولة بعد نحو $1 دقيقة."),
    (r"Request failed with status (\d+)\.", "अनुरोध विफल रहा (स्थिति $1)।", "فشل الطلب (الحالة $1)."),
    (r"Request failed \((\d+)\)", "अनुरोध विफल रहा ($1)", "فشل الطلب ($1)"),
    (r"OTP generated for local testing: (\d+)", "लोकल टेस्टिंग के लिए OTP: $1", "رمز للاختبار المحلي: $1"),
    (r"OTP sent to (.+)\. It expires in a few minutes\.", "OTP $1 पर भेजा गया। यह कुछ मिनटों में समाप्त हो जाएगा।", "أُرسل الرمز إلى $1. تنتهي صلاحيته خلال دقائق."),
    (r"Notice version (.+)\. Digital Personal Data Protection Act, 2023 \(India\)", "सूचना संस्करण $1। डिजिटल व्यक्तिगत डेटा संरक्षण अधिनियम, 2023 (भारत)", "إصدار الإشعار $1. قانون حماية البيانات الشخصية الرقمية لعام 2023 (الهند)"),
    (r"accounts with no sign-in for (\d+) days are deleted automatically\.", "जिन खातों में $1 दिनों तक साइन इन नहीं हुआ, वे अपने-आप डिलीट हो जाते हैं।", "تُحذف تلقائيًا الحسابات التي لم يُسجَّل الدخول إليها لمدة $1 يومًا."),
    (r"You accepted this notice \(version (.+)\) on (.+)\.", "आपने यह सूचना (संस्करण $1) $2 को स्वीकार की।", "قبلت هذا الإشعار (الإصدار $1) في $2."),
    (r"You have not accepted the current notice \(version (.+)\)\. Resume processing starts only after you accept it\.", "आपने मौजूदा सूचना (संस्करण $1) स्वीकार नहीं की है। इसे स्वीकार करने के बाद ही रिज़्यूमे प्रोसेस होगा।", "لم تقبل الإشعار الحالي (الإصدار $1). تبدأ معالجة السيرة بعد قبوله فقط."),
    (r"([+-]?\d+(?:\.\d+)?) pts vs previous period", "पिछली अवधि की तुलना में $1 अंक", "$1 نقطة مقارنة بالفترة السابقة"),
    (r"([+-]?\d+(?:\.\d+)?)% vs previous period", "पिछली अवधि की तुलना में $1%", "$1% مقارنة بالفترة السابقة"),
    (r"(\d+) practice days in this window", "इस अवधि में $1 अभ्यास दिन", "$1 أيام تدريب في هذه الفترة"),
    (r"(\d+) days?", "$1 दिन", "$1 يوم"),
    (r"(\d+) tests, (\d+) interviews", "$1 टेस्ट, $2 इंटरव्यू", "$1 اختبارات، $2 مقابلات"),
    (r"Completion: tests (.+), interviews (.+)", "पूर्णता: टेस्ट $1, इंटरव्यू $2", "الإكمال: الاختبارات $1، المقابلات $2"),
    (r"(\d+)/(\d+) correct", "$1/$2 सही", "$1/$2 صحيحة"),
    (r"(\d+) answered", "$1 उत्तर दिए", "تمت الإجابة على $1"),
    (r"Coding answers: (\d+), average (.+)/100", "कोडिंग उत्तर: $1, औसत $2/100", "إجابات البرمجة: $1، المتوسط $2/100"),
    (r"(quick|standard|full), (mixed|easy|medium|hard)", "$1, $2", "$1، $2"),
    (r"Week of (.+)", "$1 वाला सप्ताह", "أسبوع $1"),
    (r"Question (\d+) of (\d+)", "प्रश्न $1 / $2", "السؤال $1 من $2"),
    (r"Question (\d+) of (\d+) · Listening\.\.\.", "प्रश्न $1 / $2 · सुन रहा है...", "السؤال $1 من $2 · يستمع..."),
    (r"(\d+) · (\d+) of (\d+) answered", "$1 · $3 में से $2 उत्तर दिए", "$1 · تمت الإجابة على $2 من $3"),
    (r"You have (\d+) unanswered questions?\. Submit anyway\?", "$1 प्रश्नों के उत्तर बाकी हैं। फिर भी सबमिट करें?", "لديك $1 أسئلة بلا إجابة. هل تريد التسليم على أي حال؟"),
    (r"General practice: (.+)", "सामान्य अभ्यास: $1", "تدريب عام: $1"),
    (r"Could not submit: (.+)\. Your answers are saved; please try again\.", "सबमिट नहीं हो सका: $1। आपके उत्तर सेव हैं; कृपया फिर कोशिश करें।", "تعذّر التسليم: $1. إجاباتك محفوظة؛ يرجى المحاولة مجددًا."),
    (r"Microphone recognition stopped \((.+)\)\. Your captured text is preserved and you can continue typing\.", "माइक्रोफ़ोन पहचान रुक गई ($1)। दर्ज टेक्स्ट सुरक्षित है और आप लिखना जारी रख सकते हैं।", "توقف التعرف عبر الميكروفون ($1). النص الملتقط محفوظ ويمكنك متابعة الكتابة."),
    (r"Preparing (.+) preview\.\.\.", "$1 का प्रीव्यू तैयार हो रहा है...", "جارٍ إعداد معاينة $1..."),
    (r"Level: (.+)", "स्तर: $1", "المستوى: $1"),
    (r"Recommended for you: (.+)\.", "आपके लिए सुझाया गया: $1।", "موصى به لك: $1."),
    (r"Tailored resumes will use (.+)\.", "अनुकूलित रिज़्यूमे $1 टेम्पलेट में बनेंगे।", "ستستخدم السير المخصصة قالب $1."),
    (r"Template: (.+)", "टेम्पलेट: $1", "القالب: $1"),
    (r"Preview (.+)", "$1 का प्रीव्यू", "معاينة $1"),
    (r"For (.+) roles, recruiters scan your skills and projects first\.", "$1 भूमिकाओं में रिक्रूटर पहले आपके कौशल और प्रोजेक्ट देखते हैं।", "في أدوار $1، يطّلع مسؤولو التوظيف على مهاراتك ومشاريعك أولًا."),
    (r"A clean modern layout suits (.+) roles while staying fully ATS-readable\.", "साफ़ आधुनिक लेआउट $1 भूमिकाओं के लिए सही है और पूरी तरह ATS-पठनीय रहता है।", "يناسب التخطيط الحديث البسيط أدوار $1 ويبقى مقروءًا بالكامل لأنظمة ATS."),
    (r"(\d+) (high|medium|low) priority", "$1 $2 प्राथमिकता", "$1 بأولوية $2"),
    (r"(.+) is below interview level", "$1 इंटरव्यू स्तर से नीचे है", "$1 أقل من مستوى المقابلة"),
    (r"Skills employers ask for in (.+) that your profile does not show", "$1 में नियोक्ता जो कौशल माँगते हैं, वे आपकी प्रोफ़ाइल में नहीं हैं", "مهارات يطلبها أصحاب العمل في $1 ولا يُظهرها ملفك"),
    (r"No job leads matched (.+) in your latest run", "आपके पिछले रन में $1 के लिए कोई जॉब लीड नहीं मिली", "لم تطابق أي فرصة عمل $1 في آخر تشغيل"),
    (r"You marked (\d+) leads not relevant, mostly for (.+)", "आपने $1 लीड्स को अप्रासंगिक चिह्नित किया, ज़्यादातर $2 के कारण", "علّمت $1 فرص كغير مناسبة، غالبًا بسبب $2"),
    (r"Apply the top fix first: (.+)", "पहले सबसे ज़रूरी सुधार करें: $1", "طبّق أهم تحسين أولًا: $1"),
    (r"Revise (.+), then retake a Quick test on the same job\.", "$1 दोहराएँ, फिर उसी जॉब पर त्वरित टेस्ट दोबारा दें।", "راجع $1، ثم أعد اختبارًا سريعًا على الوظيفة نفسها."),
    (r"Learn (.+) through a small project; add them to your resume only once you can show that work\.", "एक छोटे प्रोजेक्ट से $1 सीखें; काम दिखा सकें तभी उन्हें रिज़्यूमे में जोड़ें।", "تعلّم $1 عبر مشروع صغير؛ وأضفها إلى سيرتك فقط عندما تستطيع إظهار ذلك العمل."),
    (r"Prepare two strong examples for (.+) questions using situation, action and measurable result\.", "$1 प्रश्नों के लिए स्थिति, कदम और मापने योग्य परिणाम वाले दो मज़बूत उदाहरण तैयार करें।", "حضّر مثالين قويين لأسئلة $1 باستخدام الموقف والإجراء والنتيجة القابلة للقياس."),
    (r"Based on (\d+) mock tests, (\d+) mock interviews, your resume check on (\S+) and (\d+) job leads\.", "$1 मॉक टेस्ट, $2 मॉक इंटरव्यू, $3 की रिज़्यूमे जाँच और $4 जॉब लीड्स के आधार पर।", "بناءً على $1 اختبارات تجريبية و$2 مقابلات تجريبية وفحص سيرتك في $3 و$4 فرص عمل."),
    (r"Based on (\d+) mock tests and (\d+) mock interviews\.", "$1 मॉक टेस्ट और $2 मॉक इंटरव्यू के आधार पर।", "بناءً على $1 اختبارات تجريبية و$2 مقابلات تجريبية."),
    (r"Target roles: (.+)\.", "लक्षित भूमिकाएँ: $1।", "الأدوار المستهدفة: $1."),
    (r"ATS score (\d+)/100; (\d+) fixes suggested", "ATS स्कोर $1/100; $2 सुधार सुझाए गए", "درجة ATS ‏$1/100؛ $2 تحسينات مقترحة"),
    (r"ATS score (\d+)/100", "ATS स्कोर $1/100", "درجة ATS ‏$1/100"),
    (r"(.+) (\d+)/100 over (\d+) interviews", "$1 $2/100 ($3 इंटरव्यू में)", "$1 ‏$2/100 (في $3 مقابلات)"),
    (r"Coding answers average (\d+)/100", "कोडिंग उत्तरों का औसत $1/100", "متوسط إجابات البرمجة $1/100"),
    (r"Missing: (.+)", "छूटे हुए: $1", "الناقصة: $1"),
    (r"(\d+) leads, average match (\d+)%", "$1 लीड्स, औसत मिलान $2%", "$1 فرص، متوسط التطابق $2%"),
    (r"(\d+) of (\d+) leads have no stated experience", "$2 में से $1 लीड्स में अनुभव नहीं बताया गया", "$1 من $2 فرص لا تذكر الخبرة"),
    (r"Hard questions (\d+)% correct \((\d+) answered\)", "कठिन प्रश्न $1% सही ($2 उत्तर दिए)", "الأسئلة الصعبة $1% صحيحة (تمت الإجابة على $2)"),
    (r"Code questions (\d+)% correct \((\d+) answered\)", "कोड प्रश्न $1% सही ($2 उत्तर दिए)", "أسئلة البرمجة $1% صحيحة (تمت الإجابة على $2)"),
    (r"Average (\d+)% over (\d+) tests", "$2 टेस्ट में औसत $1%", "المتوسط $1% في $2 اختبارات"),
    (r"(\d+) completed tests", "$1 पूरे टेस्ट", "$1 اختبارات مكتملة"),
    (r"(\d+) completed interviews", "$1 पूरे इंटरव्यू", "$1 مقابلات مكتملة"),
    (r"(\d+) of (\d+) rated leads not relevant", "रेट की गई $2 में से $1 लीड्स अप्रासंगिक", "$1 من $2 فرص مقيّمة غير مناسبة"),
    (r"Layout (.+)/100, text read (\d+)%", "लेआउट $1/100, पढ़ा गया टेक्स्ट $2%", "التخطيط $1/100، النص المقروء $2%"),
    (r"Matched skills: (.+)", "मेल खाते कौशल: $1", "المهارات المطابقة: $1"),
    (r"Missing required skills: (.+)", "छूटे ज़रूरी कौशल: $1", "المهارات المطلوبة الناقصة: $1"),
    (r"(.+) female voice unavailable on this device\. Azure Speech is required for all six regional voices\.", "इस डिवाइस पर $1 महिला आवाज़ उपलब्ध नहीं। सभी छह क्षेत्रीय आवाज़ों के लिए Azure Speech ज़रूरी है।", "صوت $1 الأنثوي غير متاح على هذا الجهاز. يلزم Azure Speech لجميع الأصوات الإقليمية الستة."),
    (r"(.+) · Sarah · Neural voice configured", "$1 · सारा · न्यूरल आवाज़ सेट है", "$1 · سارة · الصوت العصبي مضبوط"),
    (r"(.+) · Sarah neural", "$1 · सारा न्यूरल", "$1 · سارة العصبية"),
    (r"Match (\d+) percent", "$1 प्रतिशत मिलान", "تطابق $1 بالمئة"),
    (r"Mark (.+) as not relevant", "$1 को अप्रासंगिक चिह्नित करें", "علّم $1 كغير مناسبة"),
    (r"Core skills for (.+) that your resume does not show", "$1 के मुख्य कौशल जो आपका रिज़्यूमे नहीं दिखाता", "مهارات أساسية لدور $1 لا تُظهرها سيرتك"),
    (r"Not on your resume: (.+) \((\d+) of (\d+) core skills\)", "आपके रिज़्यूमे में नहीं: $1 ($3 में से $2 मुख्य कौशल)", "غير موجودة في سيرتك: $1 ($2 من $3 مهارات أساسية)"),
    (r"Learn (.+) and (.+), then build a project: (.+)\.", "$1 और $2 सीखें, फिर एक प्रोजेक्ट बनाएँ: $3।", "تعلّم $1 و$2، ثم ابنِ مشروعًا: $3."),
    (r"Add (.+), (.+) and (.+) to your resume's Skills section and mention each in a bullet where you used it\.", "$1, $2 और $3 को रिज़्यूमे के कौशल सेक्शन में जोड़ें और हर एक का ज़िक्र उस बिंदु में करें जहाँ आपने उसे इस्तेमाल किया।", "أضف $1، $2 و$3 إلى قسم المهارات في سيرتك واذكر كلًّا منها في نقطة استخدمته فيها."),
    (r"Add (.+) and (.+) to your resume's Skills section and mention each in a bullet where you used it\.", "$1 और $2 को रिज़्यूमे के कौशल सेक्शन में जोड़ें और हर एक का ज़िक्र उस बिंदु में करें जहाँ आपने उसे इस्तेमाल किया।", "أضف $1 و$2 إلى قسم المهارات في سيرتك واذكر كلًّا منها في نقطة استخدمته فيها."),
    (r"Add (.+), (.+) and (.+) to your resume if you have used them, with one bullet showing where\.", "अगर आपने $1, $2 और $3 इस्तेमाल किए हैं तो उन्हें रिज़्यूमे में जोड़ें, एक बिंदु के साथ जो दिखाए कहाँ।", "أضف $1، $2 و$3 إلى سيرتك إن كنت قد استخدمتها، مع نقطة تبيّن أين."),
    (r"Add (.+) and (.+) to your resume if you have used them, with one bullet showing where\.", "अगर आपने $1 और $2 इस्तेमाल किए हैं तो उन्हें रिज़्यूमे में जोड़ें, एक बिंदु के साथ जो दिखाए कहाँ।", "أضف $1 و$2 إلى سيرتك إن كنت قد استخدمتها، مع نقطة تبيّن أين."),
    (r"List (.+), (.+) and (.+) in your Skills section; your resume already shows you have used them\.", "$1, $2 और $3 को अपने कौशल सेक्शन में लिखें; आपका रिज़्यूमे पहले से दिखाता है कि आपने इन्हें इस्तेमाल किया है।", "أدرج $1، $2 و$3 في قسم المهارات؛ فسيرتك تُظهر أنك استخدمتها."),
    (r"List (.+) and (.+) in your Skills section; your resume already shows you have used them\.", "$1 और $2 को अपने कौशल सेक्शन में लिखें; आपका रिज़्यूमे पहले से दिखाता है कि आपने इन्हें इस्तेमाल किया है।", "أدرج $1 و$2 في قسم المهارات؛ فسيرتك تُظهر أنك استخدمتها."),
    (r"Consider a recognised certification such as (.+) or (.+); list it once you have earned it\.", "$1 या $2 जैसे किसी मान्यता प्राप्त सर्टिफ़िकेशन पर विचार करें; मिलने के बाद ही उसे जोड़ें।", "فكّر في شهادة معترف بها مثل $1 أو $2؛ وأدرجها بعد حصولك عليها."),
    (r"Learn (.+), then build a project: (.+)\.", "$1 सीखें, फिर एक प्रोजेक्ट बनाएँ: $2।", "تعلّم $1، ثم ابنِ مشروعًا: $2."),
    (r"Skills for (.+) on your profile but missing from your resume", "$1 के कौशल जो आपकी प्रोफ़ाइल में हैं पर रिज़्यूमे में नहीं", "مهارات لدور $1 في ملفك لكنها غائبة عن سيرتك"),
    (r"On your profile, not on your resume: (.+)", "प्रोफ़ाइल में है, रिज़्यूमे में नहीं: $1", "في ملفك وليست في سيرتك: $1"),
    (r"Add (.+) to your resume's Skills section and mention each in a bullet where you used it\.", "$1 को रिज़्यूमे के कौशल सेक्शन में जोड़ें और हर एक का ज़िक्र उस बिंदु में करें जहाँ आपने उसे इस्तेमाल किया।", "أضف $1 إلى قسم المهارات في سيرتك واذكر كلًّا منها في نقطة استخدمته فيها."),
    (r"Recruiters for (.+) look for project evidence from early-career candidates", "$1 के रिक्रूटर शुरुआती करियर वाले उम्मीदवारों से प्रोजेक्ट का प्रमाण देखते हैं", "يبحث مسؤولو التوظيف لدور $1 عن أدلة مشاريع لدى المرشحين في بداية مسيرتهم"),
    (r"No certification listed for (.+)", "$1 के लिए कोई सर्टिफ़िकेशन नहीं दिया गया", "لا توجد شهادة مذكورة لدور $1"),
    (r"Consider a recognised certification such as (.+); list it once you have earned it\.", "$1 जैसे किसी मान्यता प्राप्त सर्टिफ़िकेशन पर विचार करें; मिलने के बाद ही उसे जोड़ें।", "فكّر في شهادة معترف بها مثل $1؛ وأدرجها بعد حصولك عليها."),
    (r"Add (.+) to your resume if you have used them, with one bullet showing where\.", "अगर आपने $1 इस्तेमाल किए हैं तो उन्हें रिज़्यूमे में जोड़ें, एक बिंदु के साथ जो दिखाए कहाँ।", "أضف $1 إلى سيرتك إن كنت قد استخدمتها، مع نقطة تبيّن أين."),
    (r"In 2 or more of your leads: (.+)", "आपकी 2 या अधिक लीड्स में: $1", "في فرصتين أو أكثر من فرصك: $1"),
    (r"List (.+) in your Skills section; your resume already shows you have used them\.", "$1 को अपने कौशल सेक्शन में लिखें; आपका रिज़्यूमे पहले से दिखाता है कि आपने इन्हें इस्तेमाल किया है।", "أدرج $1 في قسم المهارات؛ فسيرتك تُظهر أنك استخدمتها."),
    (r"Add a 2-3 line summary naming (.+), your years of experience and your top three skills\.", "2-3 पंक्तियों का सारांश जोड़ें जिसमें $1, आपके अनुभव के वर्ष और शीर्ष तीन कौशल हों।", "أضف ملخصًا من 2-3 أسطر يذكر $1 وسنوات خبرتك وأهم ثلاث مهارات لديك."),
    (r"(\d+) of (\d+) bullets include a number", "$2 में से $1 बिंदुओं में संख्या है", "$1 من $2 نقاط تتضمن رقمًا"),
    (r"(\d+) shown of (\d+) found", "$2 मिलीं, $1 दिखाई गईं", "عُرضت $1 من $2"),
    (r"(\d+) found, none fit your experience, role or location", "$1 मिलीं, कोई आपके अनुभव, भूमिका या स्थान से मेल नहीं खाती", "وُجدت $1، ولا تناسب أيٌّ منها خبرتك أو دورك أو موقعك"),
    (r"Not connected: (.+)\. These search Indian job boards beyond LinkedIn and Naukri; connecting them needs an API key from each provider\.", "जुड़े नहीं: $1। ये LinkedIn और Naukri से आगे भारतीय जॉब बोर्ड खोजते हैं; इन्हें जोड़ने के लिए हर प्रदाता की API की चाहिए।", "غير متصلة: $1. تبحث هذه في مواقع وظائف هندية إلى جانب LinkedIn وNaukri؛ ويتطلب ربطها مفتاح API من كل مزوّد."),
    ('Not shown: (.+)', 'नहीं दिखाई गईं: $L1', 'لم تُعرض: $L1'),
    (r"Searched one title: (.+)\.", "एक पद खोजा गया: $1।", "تم البحث عن مسمى واحد: $1."),
    (r"Searched (\d+) titles: (.+)\.", "$1 पद खोजे गए: $2।", "تم البحث عن $1 مسميات: $2."),
    (r"(\d+) postings found, (\d+) shown here\.", "$1 पोस्टिंग मिलीं, $2 यहाँ दिखाई गईं।", "وُجد $1 إعلان وظيفة، وعُرض هنا $2."),
    (r"(\d+) more good matches beyond the limit", "सीमा से आगे $1 और अच्छे मिलान", "$1 تطابقات جيدة أخرى تتجاوز الحد"),
    ('(\\d+) outside your locations', '$1 आपके स्थानों से बाहर', '$1 خارج مواقعك'),
    ('(\\d+) need more experience than you have', '$1 में आपसे ज़्यादा अनुभव चाहिए', '$1 تتطلب خبرة أكثر مما لديك'),
    ('(\\d+) do not state the experience needed', '$1 में ज़रूरी अनुभव नहीं बताया गया', '$1 لا تذكر الخبرة المطلوبة'),
    ('(\\d+) a different role', '$1 अलग भूमिका', '$1 لدور مختلف'),
    ('(\\d+) skills do not match', '$1 में कौशल मेल नहीं खाते', '$1 لا تطابق مهاراتها'),
    ('(\\d+) remote \\(you turned remote off\\)', '$1 रिमोट (आपने रिमोट बंद किया है)', '$1 عن بُعد (أوقفت خيار العمل عن بُعد)'),
    ('(\\d+) job details hidden by the site', '$1 के विवरण साइट ने छिपाए', '$1 أخفى الموقع تفاصيلها'),
    ('(\\d+) no company named', '$1 में कंपनी का नाम नहीं', '$1 بلا اسم شركة'),
    ('(\\d+) search pages instead of postings', '$1 पोस्टिंग की जगह सर्च पेज', '$1 صفحات بحث وليست إعلانات'),
    ('(\\d+) more matched \\(per-source limit reached\\)', '$1 और मेल खाईं (प्रति स्रोत सीमा पूरी)', '$1 أخرى مطابقة (بلغ حد كل مصدر)'),
    ('(\\d+) expired or duplicates', '$1 समाप्त या दोहराई गईं', '$1 منتهية أو مكررة'),
    ('Show your (\\d+) leads from (.+)', '$2 की अपनी $1 लीड्स दिखाएँ', 'اعرض فرصك الـ$1 من $2'),
    ('Showing leads from your run on (.+)', '$1 के रन की लीड्स दिखाई जा रही हैं', 'تُعرض فرص تشغيلك في $1'),
    ('(.+) You can enter your details yourself\\.', '$1 आप अपना विवरण खुद भर सकते हैं।', '$1 يمكنك إدخال بياناتك بنفسك.'),
    ('Saved resume: (.+)\\. Upload a file only to replace it\\.', 'सहेजा गया रिज़्यूमे: $1। केवल बदलने के लिए फ़ाइल अपलोड करें।', 'السيرة الذاتية المحفوظة: $1. ارفع ملفًا فقط لاستبدالها.'),
    (r"(.+) \(opens in a new tab\)", "$1 (नए टैब में खुलता है)", "$1 (يفتح في علامة تبويب جديدة)"),
]

# Our own sentences that contain links or markup, swapped whole.
HTML = {
    "consent": (
        'मैं <a href="/privacy">गोपनीयता सूचना</a> से सहमत हूँ। रिक्रूटर ईमेल हर एक की मेरी स्वीकृति के बाद ही भेजे जाते हैं।',
        'أوافق على <a href="/privacy">إشعار الخصوصية</a>. لا تُرسل رسائل مسؤولي التوظيف إلا بعد موافقتي على كل واحدة.',
    ),
    "required-note": (
        '<span class="req">*</span> ज़रूरी',
        '<span class="req">*</span> مطلوب',
    ),
}


def parse_rows() -> dict[str, tuple[str, str]]:
    rows: dict[str, tuple[str, str]] = {}
    for number, line in enumerate(STRINGS.strip("\n").splitlines(), start=1):
        if not line.strip():
            continue
        parts = line.split("\t")
        if len(parts) != 3 or not all(part.strip() for part in parts):
            raise ValueError(f"Row {number} needs English, Hindi and Arabic separated by tabs: {line!r}")
        english, hindi, arabic = (part.strip() for part in parts)
        rows[english] = (hindi, arabic)
    return rows


# Language packs written to static/ui/i18n. Hindi is switched off for now; its
# translations stay in the table so it can be re-enabled by adding "hi" here
# and to LANGUAGES in src/job_hunting_agent/pages.py.
ENABLED_PACKS = ("ar",)
PACK_COLUMNS = {"hi": (0, ", "), "ar": (1, "، ")}


def build(output_dir: Path) -> None:
    rows = parse_rows()
    for code in ENABLED_PACKS:
        index, separator = PACK_COLUMNS[code]
        pack = {
            "lang": code,
            "listSeparator": separator,
            "strings": {english: values[index] for english, values in rows.items()},
            "patterns": [[source, (hindi, arabic)[index]] for source, hindi, arabic in PATTERNS],
            "html": {key: values[index] for key, values in HTML.items()},
        }
        text = json.dumps(pack, ensure_ascii=False, indent=1, sort_keys=False)
        (output_dir / f"{code}.js").write_text(
            f"/* Generated by scripts/i18n_strings.py; edit that file, not this one. */\nwindow.JHA_I18N = {text};\n",
            encoding="utf-8",
        )


if __name__ == "__main__":
    target = Path(__file__).resolve().parents[1] / "src" / "job_hunting_agent" / "static" / "ui" / "i18n"
    target.mkdir(parents=True, exist_ok=True)
    build(target)
    for code in PACK_COLUMNS:
        if code not in ENABLED_PACKS:
            (target / f"{code}.js").unlink(missing_ok=True)  # a disabled language is not served
    print(f"Wrote {', '.join(f'{code}.js' for code in ENABLED_PACKS)} ({len(parse_rows())} strings, {len(PATTERNS)} patterns)")
