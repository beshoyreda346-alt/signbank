/* Texts: key: [Arabic, English]. Edit wording here only. */
(() => {
  const T = {
    notRecognized:['ما اتعرفتش على إشارة. حاول تاني والإضاءة كويسة، أو اكتب طلبك.','No sign was recognised. Try again with good light, or type your request.'],
    staffTitle:['لوحة الموظف','Staff desk'],
    filterLabel:['عرض:','Show:'],
    refresh:['تحديث','Refresh'],
    fNew:['الجديدة','New'],
    fAnswered:['تم الرد','Answered'],
    fAll:['الكل','All'],
    noRequests:['مفيش طلبات دلوقتي.','No requests right now.'],
    replyLabel:['ردك على العميل','Your reply to the customer'],
    sendReply:['إرسال الرد','Send reply'],
    rqNew:['جديد','New'],
    rqAnswered:['تم الرد','Answered'],
    bSign:['إشارة','Sign'],
    bTyped:['كتابة','Typed'],
    bEdited:['معدّل','Edited'],
    bConf:['ثقة','confidence'],
    newReq:['وصل طلب جديد','New request received'],
    myReply:['رد الموظف:','Staff reply:'],
    newReply:['وصلك رد من الموظف ⬇','You have a reply from staff ⬇'],
    needCamera:['شغّل الكاميرا الأول.','Turn the camera on first.'],
    simulated:['نموذج تجريبي','test model'],
    frameNotice:['عند الترجمة، صورة واحدة من الكاميرا بتتبعت للسيرفر للتحليل ولا تُحفظ.','When translating, one camera frame is sent to the server for analysis and is not stored.'],
    err_invalid_credentials:['البريد أو كلمة المرور غير صحيحة','Wrong email or password'],
    err_email_taken:['البريد ده مسجل قبل كده','This email is already registered'],
    err_rate_limited:['محاولات كتير. استنى شوية وحاول تاني','Too many attempts. Wait and retry'],
    err_invalid_input:['راجع البيانات المدخلة','Please check your input'],
    err_unauthorized:['انتهت الجلسة، سجّل الدخول تاني','Session expired, please sign in again'],
    err_forbidden:['مش مسموح لك بالعملية دي','Not allowed'],
    err_already_answered:['الطلب ده اتردّ عليه','Already answered'],
    err_network:['مفيش اتصال بالسيرفر','Cannot reach the server'],
    demoMode:['وضع العرض','Presentation mode'],
    navHow:['إزاي بيشتغل','How it works'], navServices:['الخدمات','Services'], navFaq:['أسئلة شائعة','FAQ'],
    otherLang:['English','العربية'], signin:['تسجيل الدخول','Sign in'], signup:['إنشاء حساب','Sign up'], signout:['خروج','Sign out'],
    heroTitle:['تعاملك مع البنك بلغتك وباستقلالية','Banking in your language, on your own'],
    heroText:['أشّر للكاميرا، راجع النص، وابعته لموظف البنك. وللمكفوفين: اسمع المستند ووافق عليه.','Sign to the camera, check the text, send it to the bank. Blind customers can listen to a document and approve it.'],
    s1:['عايز أعرف رصيد حسابي.','I want to check my balance.'],
    try:['جرّب الترجمة','Try translation'], mockOk:['مفيش إرسال من غير تأكيدك','Nothing sent without your OK'],
    modes:['اختار الوضع المناسب ليك','Choose your mode'], deafMode:['وضع الصم والبكم','Deaf and mute mode'], blindMode:['وضع المكفوفين','Blind mode'],
    deafText:['ترجمة الإشارة لنص مع خطوة تأكيد','Sign to text with a confirmation step'], blindText:['قراءة المستند بالصوت والموافقة بالبصمة','Listen to a document and approve by fingerprint'],
    step1:['أشّر','Sign'], step1t:['شغّل الكاميرا وقول طلبك بالإشارة.','Turn on the camera and sign your request.'],
    step2:['راجع','Check'], step2t:['اقرأ النص وصحّحه لو فيه غلط.','Read the text and fix any mistake.'],
    step3:['أرسل','Send'], step3t:['الطلب يتبعت بعد ما تضغط نعم بس.','It is sent only after you press Yes.'],
    srvBalance:['معرفة الرصيد','Balance'], srvTransfer:['تحويل أموال','Transfer'], srvCard:['إيقاف كارت','Block a card'], srvSign:['الموافقة على مستند','Approve a document'],
    secTitle:['الأمان والخصوصية','Security and privacy'],
    secText:['كل طلب مالي بيتأكد منك الأول. الواجهة لا تخزن صورة البصمة ولا كلمة المرور.','Every request is confirmed first. The interface stores no fingerprint image or password.'],
    q1:['هل الترجمة حقيقية دلوقتي؟','Is the translation real yet?'], a1:['لأ، دي محاكاة لحد ما نربط نموذج الذكاء الاصطناعي.','No, it is simulated until the AI model is connected.'],
    q2:['لو الترجمة غلط؟','What if the translation is wrong?'], a2:['اضغط لأ، وبعدين أعد الإشارة أو عدّل النص.','Press No, then sign again or edit the text.'],
    q3:['هل البصمة توقيع قانوني؟','Is the fingerprint a legal signature?'], a3:['دي نموذج تجريبي للموافقة الإلكترونية، والاعتماد القانوني يرجع للبنك والقانون.','This is a prototype of electronic approval. Legal validity depends on the bank and the law.'],
    account:['حسابك','Your account'], name:['الاسم بالكامل','Full name'], email:['البريد الإلكتروني','Email'], phone:['رقم الموبايل','Mobile number'],
    password:['كلمة المرور (٨ حروف على الأقل)','Password (8+ characters)'], confirmPass:['تأكيد كلمة المرور','Confirm password'],
    checkField:['راجع البيانات: ','Please check: '], mismatch:['كلمتا المرور مش متطابقتين','Passwords do not match'], error:['حصل خطأ، حاول تاني','Something went wrong, try again'],
    camOff:['الكاميرا مقفولة','Camera is off'], camToggle:['تشغيل / إيقاف الكاميرا','Camera on / off'], camFail:['الكاميرا مش متاحة. اسمح بالإذن أو اكتب طلبك.','Camera unavailable. Allow access or type instead.'],
    startSign:['ابدأ الإشارة','Start signing'], textLabel:['النص المترجم','Translated text'], confidence:['ثقة الذكاء الاصطناعي','AI confidence'], low:['⚠ الثقة قليلة، راجع كويس. ','⚠ Low confidence, check carefully. '],
    confirmQ:['هل ده بالظبط اللي تقصده؟','Is this exactly what you mean?'], yes:['✓ نعم، أرسل','✓ Yes, send'], no:['✕ لأ','✕ No'],
    retry:['أعد الإشارة','Sign again'], edit:['عدّل النص','Edit text'], cancel:['إلغاء','Cancel'], review:['راجع النص','Review text'], type:['اكتب بدل الإشارة','Type instead'],
    sentTitle:['الطلبات المرسلة','Sent requests'],
    st_idle:['جاهز: ابدأ الإشارة أو اكتب','Ready: sign or type'], st_camera:['● الكاميرا شغالة: مستني الإشارة','● Camera on: waiting for a gesture'], st_listening:['✋ اشّر دلوقتي، بيقرأ الإشارة...','✋ Sign now, reading your signs...'],
    st_confirm:['؟ مستني تأكيدك','? Waiting for your confirmation'], st_fix:['✎ لم يُرسل: اختار التصحيح','✎ Not sent: choose a fix'], st_edit:['✎ تعديل: لم يُرسل','✎ Editing: not sent'],
    st_sending:['... جاري الإرسال','Sending...'], st_sent:['✓ اتبعت للموظف','✓ Sent to representative'], st_demo:['لم يُرسل الطلب. سجّل الدخول للإرسال.','Not sent. Sign in to send.'], st_fail:['! لم يتأكد الإرسال، اضغط نعم تاني','! Not confirmed as sent, press Yes again'],
    signTitle:['الموافقة على مستند','Approve a document'], headphones:['استخدم سماعة عشان محدش يسمع بياناتك.','Use headphones so others cannot hear your data.'],
    docTitle:['طلب تحويل','Transfer request'], docBody:['أوافق على تحويل ٥٠٠ جنيه مصري من حسابي إلى الحساب المحدد.','I approve transferring 500 EGP from my account to the selected account.'],
    read:['🔊 اقرأ المستند','🔊 Read the document'], stop:['أوقف الصوت','Stop audio'], agree:['سمعت وفهمت وموافق','I have read or heard it and agree'], finger:['تأكيد بالبصمة','Confirm by fingerprint'],
    staff:['اطلب مساعدة موظف','Ask staff for help'], failDemo:['جرّب حالة فشل البصمة','Simulate fingerprint failure'], sg_start:['اقرأ أو اسمع المستند الأول','Read or listen to the document first'], sg_finger:['حط صباعك: اضغط تأكيد بالبصمة','Press Confirm by fingerprint'], sg_wait:['جاري التحقق...','Verifying...'],
    sg_ok:['✓ تمت الموافقة','✓ Approved'], sg_fail:['فشل التحقق. حاول تاني أو اطلب موظف.','Verification failed. Retry or ask staff.'], sg_staff:['توجه لموظف البنك. لم تتم الموافقة.','Please see a staff member. Not approved.'],
    a11y:['إمكانية الوصول','Accessibility'], optBig:['نص أكبر','Bigger text'], optContrast:['تباين عالي','High contrast'], optCalm:['ألوان هادية','Low saturation'], optCursor:['مؤشر كبير','Big cursor'],
    optSpacing:['تباعد السطور','Spacing'], optLinks:['تمييز الروابط','Highlight links'], optEasy:['خط أسهل','Simple font'], optStill:['إيقاف الحركة','Stop motion'], pageRead:['اقرأ الصفحة','Read page'], reset:['إعادة ضبط','Reset settings'],
    noVoice:['الصوت بهذه اللغة غير متاح على جهازك','No voice for this language on this device'], footer:['SignBank © 2026 · مشروع أكاديمي','SignBank © 2026 · Academic project'],
  };
  let lang = 'ar';
  try { lang = localStorage.getItem('sb-lang') || 'ar'; } catch {}
  const t = (key) => T[key][lang === 'ar' ? 0 : 1];
  function apply() {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === 'ar' ? 'rtl' : 'ltr';
    document.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = t(el.dataset.i18n); });
    document.getElementById('a11y-btn').setAttribute('aria-label', t('a11y') + ' (Alt+A)');
    document.getElementById('a11y-close').setAttribute('aria-label', t('cancel'));
    document.dispatchEvent(new Event('langchange'));
  }
  function toggle() {
    lang = lang === 'ar' ? 'en' : 'ar';
    try { localStorage.setItem('sb-lang', lang); } catch {}
    apply();
  }
  window.I18n = { t, has: (k) => k in T, apply, toggle, get lang() { return lang; } };
})();
