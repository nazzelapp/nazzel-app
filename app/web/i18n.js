'use strict';

/* Arabic is the source language of the markup and the strings. This file maps
   it to English and walks the DOM, so nothing else in the app has to care. */
const I18N = (() => {
  const EN = {
    /* ---- shell ---- */
    'نزّل': 'Nazzel',
    'رابط': 'Link',
    'بحث': 'Search',
    'قرآن': 'Quran',
    'مكتبتي': 'Library',
    'عن التطبيق': 'About',
    'الإعدادات': 'Settings',
    'إغلاق': 'Close',
    'حذف': 'Delete',
    'ملف': 'file',
    '{n} ملف': '{n} files',

    /* ---- hero copy ---- */
    'حمّل اللي نفسك فيه': 'Download what you want',
    'فيديو، أغنية، أو سورة — من أي لينك': 'Video, song, or surah — from any link',
    'دوّر بالاسم': 'Search by name',
    'اكتب اسم الأغنية أو المقطع وهات النتيجة': 'Type the song or clip name and get results',
    'القرآن الكريم': 'The Holy Quran',
    '١١٤ سورة و٢٤٦ قارئ': '114 surahs · 246 reciters',
    'مكتبتك': 'Your library',
    'كل اللي نزّلته، في مكان واحد': 'Everything you downloaded, in one place',

    /* ---- link tab ---- */
    'لصق': 'Paste',
    'افحص اللينك': 'Check link',
    'يشتغل مع': 'Works with',
    'وأغلب المواقع': 'and most sites',
    'لقيت لينك في الحافظة': 'Found a link in your clipboard',
    'استخدمه': 'Use it',
    'الصق اللينك الأول': 'Paste the link first',
    'الحافظة فاضية': 'Clipboard is empty',
    'الصق اللينك بالضغط المطوّل في الخانة': 'Paste with a long press in the field',
    'بيفحص اللينك…': 'Checking the link…',
    'فيديو · MP4': 'Video · MP4',
    'صوت · MP3': 'Audio · MP3',
    'قص جزء من الفيديو': 'Trim part of the video',
    'إلغاء القص': 'Cancel trim',
    'من': 'From',
    'إلى': 'To',
    'النهاية': 'End',
    'سيبها فاضية تنزّل الملف كله': 'Leave empty to download the whole file',
    'الوقت بالشكل 1:30 أو 0:45': 'Use a time like 1:30 or 0:45',
    'نزّل': 'Download',
    'نزّل القائمة': 'Download playlist',
    'القائمة فيها {n} عنصر': 'Playlist has {n} items',
    'أقصى عدد': 'Max items',
    'مش قادر أوصل للملف من هنا': 'Cannot reach this file from here',
    'ابعت للمطور': 'Message the developer',
    'فتحنا واتساب على شات المطور واللينك مكتوب. اضغط إرسال.': 'Opened WhatsApp with the developer chat and the link written. Press send.',
    'فتحنا واتساب على شات المطور واللينك مكتوب. اضغط إرسال، واللينك كمان اتنسخ.': 'Opened WhatsApp with the link written. Press send — it is copied too.',
    'عايز أنزّل اللينك ده ومش عارف، ممكن تساعدني؟': 'I want to download this link and cannot, can you help?',

    /* ---- search ---- */
    'اسم الأغنية أو المقطع': 'Song or clip name',
    'ابحث': 'Search',
    'اكتب اسم الأغنية أو المقطع الأول': 'Type the song or clip name first',
    'بيدور على «{q}»…': 'Searching for “{q}”…',
    'نتايج أكتر': 'More results',
    'بيجيب…': 'Loading…',
    'مفيش حاجة بالاسم ده': 'Nothing by that name',
    'مفيش نتايج للبحث ده. جرّب كلمة تانية.': 'No results for this search. Try another word.',

    /* ---- quran ---- */
    'اسم السورة أو رقمها': 'Surah name or number',
    'قراء مشهورين': 'Popular reciters',
    'كل السور (١١٤)': 'All surahs (114)',
    'كل السور': 'All surahs',
    'نزّل السورة': 'Download surah',
    'تلاوات كاملة من mp3quran.net — بدون إعلانات وبدون تسجيل.': 'Full recitations from mp3quran.net — no ads, no sign-up.',
    'اكتب اسم السورة أو رقمها': 'Type the surah name or number',
    'اختار القارئ': 'Pick a reciter',
    'اخترت سورة {name}': 'Selected surah {name}',
    'مش قادر يجيب قائمة القراء، اتأكد من النت': 'Could not load the reciter list, check your connection',
    'مفيش سورة بالاسم ده': 'No surah by that name',
    'دوّر على سورة': 'Search a surah',

    /* ---- library ---- */
    'دوّر في اللي نزّلته': 'Search your downloads',
    'بيقرا مكتبتك…': 'Reading your library…',
    'مكتبتك فاضية لسه': 'Your library is empty',
    'كل حاجة تنزّلها بتتسجل هنا، وتقدر تحفظها أو تحذفها في أي وقت.': 'Everything you download is listed here; save or delete it any time.',
    'اتحذف': 'Deleted',

    /* ---- job sheet ---- */
    'جاري التنزيل…': 'Downloading…',
    'بيجهّز الخيارات…': 'Preparing options…',
    'تم التنزيل': 'Downloaded',
    'مش قادر ينزّل': 'Could not download',
    'حصل خطأ': 'Something went wrong',
    'تنزيل حاجة تانية': 'Download something else',
    'حفظ الملف في الموبايل': 'Save file to phone',
    'حوّله MP3': 'Convert to MP3',
    'ضغط الحجم': 'Compress size',
    'بيحوّل لـ MP3…': 'Converting to MP3…',
    'بيضغط الحجم…': 'Compressing…',
    'حصل خطأ في الاتصال': 'Connection error',

    /* ---- settings ---- */
    'اللغة': 'Language',
    'العربية': 'العربية',
    'المظهر': 'Appearance',
    'داكن': 'Dark',
    'فاتح': 'Light',
    'إعدادات التنزيل الافتراضية': 'Default download settings',
    'الجودة': 'Quality',
    'أعلى جودة': 'Highest',
    'الصيغة': 'Format',
    'فيديو': 'Video',
    'صوت': 'Audio',
    'حفظ التنزيل في المكتبة تلقائياً': 'Save finished downloads to the library',
    'بتتطبق على صفحة الرابط، وتقدر تغيّرها لأي تنزيل لوحده.': 'Applies to the link screen; you can still change it for any single download.',
    'تم الحفظ': 'Saved',

    /* ---- about ---- */
    'تم التطوير بواسطة المطور': 'Built by the developer',
    'نزّل · الإصدار 1.1': 'Nazzel · version 1.1',
    'الإصدار 1.1 · يشتغل على جهازك': 'Version 1.1 · runs on your device',
    'للتواصل: واتساب': 'Contact: WhatsApp',
    'بينزّل إيه؟': 'What does it download?',
    'فيديو أو صوت من أي لينك يدعمه yt-dlp، وأغاني بالاسم، وسور القرآن كاملة، وملفات PDF.': 'Video or audio from any link yt-dlp supports, songs by name, full Quran surahs, and PDF files.',
    'الملفات فين؟': 'Where are the files?',
    'في مجلد التنزيلات في الموبايل، بعد ما تدوس «حفظ الملف». وكل تنزيل بيتسجل في «مكتبتي».': 'In your phone downloads folder after you tap “Save file”, and every download is listed in the library.',
    'علامة مائية؟': 'Watermarks?',
    'بنجيب أنضف نسخة من المصدر نفسه، ومفيش أي علامة بنضيفها. لو صاحب الفيديو حاطط علامة جوّه الفيديو نفسه، دي مش بنشيلها — مفيش طريقة نظيفة تشيلها، ومش بنزوّرها.': 'We take the cleanest copy the source itself offers and add nothing. If the owner burned a watermark into the video, we do not remove it — there is no clean way to, and we will not fake it.',
    'البحث:': 'Search:',
    'بيرجّع 10 نتايج بالاسم والمدة والقناة، وتقدر تجيب غيرهم بـ«نتايج أكتر»، وتنزّل أي واحد بضغطة من علامة ⤓.': 'Returns 10 results with name, duration and channel; “More results” fetches the rest, and ⤓ downloads any of them in one tap.',
    'القص والتحويل:': 'Trim and convert:',
    'تقدر تنزّل جزء من الفيديو بتحديد من/إلى، وبعد التنزيل تحوّله MP3 أو تضغط حجمه.': 'Download part of a video by setting from/to, then convert it to MP3 or shrink it after download.',
    'محتاج نت؟': 'Needs internet?',
    'نت وقت التنزيل بس. باقي التطبيق بيشتغل من جهازك.': 'Only while downloading. The rest runs on your device.',
    'خصوصية:': 'Privacy:',
    'مفيش حساب ولا تتبع، وكل حاجة بتحصل على جهازك.': 'No account, no tracking, everything happens on your device.',

    /* ---- errors coming from the server ---- */
    'الموقع ده مش مدعوم': 'That site is not supported.',
    'اللينك مش صحيح': 'That link is not valid.',
    'اكتب لينك كامل يبدأ بـ http': 'Enter a full link starting with http.',
    'المحتوى خاص مش متاح': 'This content is private.',
    'المحتوى مش متاح': 'This content is unavailable.',
    'الموقع رفض الطلب، جرّب تاني بعد شوية': 'The site refused the request, try again shortly.',
    'الموقع رافض الطلبات من الشبكة دي (غالباً حجب IP). جرّب من نت الموبايل أو بعد شوية': 'The site is refusing requests from this network (likely an IP block). Try mobile data or try later.',
    'الموقع محدّد عدد الطلبات (429)، استنى دقيقة وجرّب تاني': 'The site is rate-limiting requests (429). Wait a minute and try again.',
    'الموقع محدّد عدد الطلبات، استنى دقيقة وجرّب تاني': 'The site is rate-limiting requests. Wait a minute and try again.',
    'الموقع حاجب الشبكة دي مؤقتاً، جرّب من نت تاني': 'The site temporarily blocked this network, try another one.',
    'الموقع حاجب الطلبات من الشبكة دي، جرّب من نت تاني': 'The site is blocking requests from this network, try another one.',
    'إنستجرام مرجّعش أي ملف: البوست غالباً خاص أو محتاج تسجيل دخول': 'Instagram returned no file: the post is likely private or needs a login.',
    'البوست مش متاح من غير تسجيل دخول': 'This post needs a login.',
    'الموقع طالب تحقق من الشبكة دي (بيحصل مع IP السيرفرات). جرّب من نت الموبايل أو بعد شوية': 'The site wants to verify this network (common with server IPs). Try mobile data or later.',
    'الموقع طالب تحقق، جرّب تاني بعد شوية': 'The site wants a verification, try again later.',
    'المحتوى ده محتاج تسجيل دخول': 'This content needs a login.',
    'المحتوى ده مقيّد بالعمر': 'Age-restricted content.',
    'المحتوى ده محجوب جغرافياً': 'Blocked in this region.',
    'اللينك مش موجود (404)': 'Link not found (404).',
    'الموقع رفض الطلب (403)': 'The site refused the request (403).',
    'الاتصال أخد وقت طويل، جرّب تاني': 'The connection timed out, try again.',
    'مفيش اتصال بالإنترنت': 'No internet connection.',
    'الجودة المطلوبة مش متاحة في اللينك ده': 'That quality is not available for this link.',
    'محتاج ffmpeg للحاجة دي (pkg install ffmpeg)': 'This needs ffmpeg (pkg install ffmpeg).',
    'ده بث مباشر، مش ممكن تنزيله كملف': 'This is a live stream, it cannot be saved as a file.',
    'مفيش ملف أقدر أنزّله من اللينك ده': 'No downloadable file at this link.',
    'الملف طلب تسجيل دخول أو الصفحة رجّعت صفحة ويب بدل الملف': 'The file needs a login, or the page returned HTML instead of the file.',
    'القص محتاج ffmpeg (pkg install ffmpeg)': 'Trimming needs ffmpeg (pkg install ffmpeg).',
    'اللينك مافيهوش ملف وسائط (يمكن يكون منشور نصي أو صورة)': 'No media in this link (maybe a text post or an image).',
    'مفيش لينك': 'No link.',
    'القارئ مش موجود': 'Reciter not found.',
    'حصل خطأ غير متوقع': 'Unexpected error.',
    'مفيش ملف وسائط': 'No media file.',
    'الصفحة دي بتعرض الملف جوه عارض أو محتاجة تسجيل دخول، والتطبيق مش بيفتح متصفح كامل. ابعت اللينك للمطور على واتساب وهو ينزّلهولك. ولو الملف ورا حسابك أو دفع، ده كمان شغل المطور مش التطبيق.':
      'This page shows the file inside a viewer or needs a login, and the app does not open a full browser. Send the link to the developer on WhatsApp and he will get it for you. If the file is behind your account or a payment, that is the developer\'s job too, not the app\'s.',
    'مش قادر ينزّل': 'Could not download',
    'اختار جودة الأول': 'Pick a quality first',
  };

  const ATTRS = ['placeholder', 'aria-label', 'title'];
  const originalText = new WeakMap();
  let lang = 'ar';

  function t(s, vars) {
    let out = (lang === 'en' && EN[s]) ? EN[s] : s;
    if (vars) for (const k in vars) out = out.split('{' + k + '}').join(vars[k]);
    return out;
  }

  function localizeText(root) {
    if (lang !== 'en' || !root) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const n of nodes) {
      const raw = n.nodeValue;
      const key = raw.trim();
      if (!key) continue;
      const parent = n.parentElement;
      let out = null;
      if (parent && parent.classList.contains('brand-name')) out = 'Nazzel';
      else if (EN[key]) out = EN[key];
      if (!out) continue;
      if (!originalText.has(n)) originalText.set(n, raw);
      n.nodeValue = raw.replace(key, out);
    }
  }

  function localizeAttrs(root) {
    if (!root || !root.querySelectorAll) return;
    const list = [root, ...root.querySelectorAll(ATTRS.map(a => '[' + a + ']').join(','))];
    for (const el of list) {
      for (const a of ATTRS) {
        if (!el.hasAttribute || !el.hasAttribute(a)) continue;
        const store = 'i18n' + a.replace('-', '');
        if (!el.dataset[store]) el.dataset[store] = el.getAttribute(a);
        const orig = el.dataset[store];
        el.setAttribute(a, lang === 'en' ? (EN[orig] || orig) : orig);
      }
    }
  }

  function restore(root) {
    if (!root) return;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    const nodes = [];
    while (walker.nextNode()) nodes.push(walker.currentNode);
    for (const n of nodes) {
      if (originalText.has(n)) { n.nodeValue = originalText.get(n); originalText.delete(n); }
    }
    localizeAttrs(root);
  }

  function localize(root) {
    if (!root) return;
    if (lang === 'en') { localizeText(root); localizeAttrs(root); }
    else restore(root);
  }

  function setLang(next) {
    lang = next === 'en' ? 'en' : 'ar';
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'en' ? 'ltr' : 'rtl';
    document.body.dir = lang === 'en' ? 'ltr' : 'rtl';
    localize(document.body);
  }

  return { t, localize, setLang, get lang() { return lang; } };
})();

window.I18N = I18N;
window.t = I18N.t;
window.localize = I18N.localize;
