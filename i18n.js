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
    frameNoticeLocal:['وضع تجريبي محلي: لا تُلتقط صور للتحليل ولا تُرسل للسيرفر. النص الناتج عينة جاهزة وليس ترجمة لإشارتك.','Local demo mode: no analysis frames are captured or sent to a server. The resulting text is a preset sample, not a translation of your signing.'],
    frameNoticeLive:['عند بدء الترجمة، يلتقط المتصفح ١٢ صورة على مدار نحو ٦ ثوانٍ ويرسلها لخادم SIGNBANK. النموذج التجريبي الافتراضي يتجاهل الصور ويعرض عينة؛ إذا تم إعداد نموذج رؤية فسيحللها الخادم. لا يحفظ التطبيق الصور في قاعدة البيانات.','Starting translation captures 12 frames over about 6 seconds and sends them to the SIGNBANK server. The default mock recognizer ignores the frames and returns a sample; a configured vision model processes them. The application does not save the images in its database.'],
    recognitionSimulated:['وضع تجريبي: النص عينة جاهزة وليس تعرّفًا على إشارتك.','Demo only: this is a preset sample, not recognition of your signing.'],
    recognitionModel:['ناتج نموذج الرؤية؛ قد يكون غير دقيق. راجعه قبل الإرسال.','Vision-model output; it may be inaccurate. Review it before sending.'],
    demoMode:['وضع تجريبي: لا تُنفذ أي معاملة بنكية حقيقية.','Demo mode: no real banking transaction is performed.'],
    approvalDemoWarning:['محاكاة تعليمية فقط: لا تستخدم بصمة ولا تتحقق من الهوية ولا تُنشئ موافقة بنكية حقيقية.','Educational simulation only: it does not use a fingerprint, verify identity, or create a real banking approval.'],
    approvalDemoSuccess:['تم تشغيل المحاكاة فقط؛ لم يتم التحقق من الهوية أو اعتماد المستند.','Demo simulation completed only; identity was not verified and the document was not approved.'],
    approvalDemoFailure:['فشلت المحاكاة التجريبية؛ لم تتم محاولة تحقق بيومتري.','Demo simulation failed; no biometric verification was attempted.'],
    err_invalid_credentials:['البريد أو كلمة المرور غير صحيحة','Wrong email or password'],
    err_email_taken:['البريد ده مسجل قبل كده','This email is already registered'],
    err_rate_limited:['محاولات كتير. استنى شوية وحاول تاني','Too many attempts. Wait and retry'],
    err_invalid_input:['راجع البيانات المدخلة','Please check your input'],
    err_unauthorized:['انتهت الجلسة، سجّل الدخول تاني','Session expired, please sign in again'],
    err_forbidden:['مش مسموح لك بالعملية دي','Not allowed'],
    err_already_answered:['الطلب ده اتردّ عليه','Already answered'],
    err_network:['مفيش اتصال بالسيرفر','Cannot reach the server'],
    navHow:['إزاي بيشتغل','How it works'], navServices:['الخدمات','Services'], navFaq:['أسئلة شائعة','FAQ'],
    otherLang:['English','العربية'], signin:['تسجيل الدخول','Sign in'], signup:['إنشاء حساب','Sign up'], signout:['خروج','Sign out'],
    heroTitle:['تعاملك مع البنك بلغتك وباستقلالية','Banking in your language, on your own'],
    heroText:['أشّر للكاميرا، راجع النص، وابعته لموظف البنك. وللمكفوفين: اسمع شرحًا تجريبيًا للمستند.','Sign to the camera, review the text, and send it to bank staff. Blind customers can listen to a demo document explanation.'],
    s1:['عايز أعرف رصيد حسابي.','I want to check my balance.'],
    try:['جرّب الترجمة','Try translation'], mockOk:['مفيش إرسال من غير تأكيدك','Nothing sent without your OK'],
    modes:['اختار الوضع المناسب ليك','Choose your mode'], deafMode:['وضع الصم والبكم','Deaf and mute mode'], blindMode:['وضع المكفوفين','Blind mode'],
    deafText:['تجربة تعرّف تجريبية أو مدعومة بنموذج، مع مراجعة قبل الإرسال','Try demo or model-based recognition, with review before sending'], blindText:['قراءة مستند تجريبي وتشغيل محاكاة موافقة غير بيومترية','Listen to a demo document and run a non-biometric approval simulation'],
    step1:['أشّر','Sign'], step1t:['شغّل الكاميرا وقول طلبك بالإشارة.','Turn on the camera and sign your request.'],
    step2:['راجع','Check'], step2t:['اقرأ النص وصحّحه لو فيه غلط.','Read the text and fix any mistake.'],
    step3:['أرسل','Send'], step3t:['الطلب يتبعت بعد ما تضغط نعم بس.','It is sent only after you press Yes.'],
    srvBalance:['معرفة الرصيد','Balance'], srvTransfer:['تحويل أموال','Transfer'], srvCard:['إيقاف كارت','Block a card'], srvSign:['الموافقة على مستند','Approve a document'],
    secTitle:['الأمان والخصوصية','Security and privacy'],
    secText:['النموذج لا ينفذ معاملات بنكية أو موافقات قانونية. راجع النص قبل إرساله لموظف.','This prototype does not execute banking transactions or legal approvals. Review text before sending it to staff.'],
    q1:['هل الترجمة حقيقية دلوقتي؟','Is the translation real yet?'], a1:['التعرّف تجريبي افتراضيًا؛ عند إعداد نموذج رؤية قد يظهر ناتجه مع تنبيه أنه غير متحقق من دقته.','Recognition is simulated by default; a configured vision model may return output, but its accuracy is not validated.'],
    q2:['لو الترجمة غلط؟','What if the translation is wrong?'], a2:['اضغط لأ، وبعدين أعد الإشارة أو عدّل النص.','Press No, then sign again or edit the text.'],
    q3:['هل محاكاة الموافقة تتحقق من البصمة أو تعتمد مستندًا؟','Does the approval simulation verify a fingerprint or approve a document?'], a3:['لأ. دي محاكاة واجهة فقط؛ لا تستخدم بصمة ولا تتحقق من الهوية ولا تعتمد مستندًا.','No. It is an interface simulation only; it does not use a fingerprint, verify identity, or approve a document.'],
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
    st_sending:['... جاري الإرسال','Sending...'], st_sent:['✓ اتبعت للموظف','✓ Sent to representative'], st_demoSent:['محاكاة فقط: الطلب لم يصل لموظف.','Demo only: the request was not sent to staff.'], st_demoOnly:['النص عينة تجريبية ولم يُرسل. عدّله أو اكتبه بنفسك لإرساله.','Preset demo text was not sent. Edit or type the request yourself to send it.'], st_demo:['محاكاة فقط: لم يُرسل الطلب. سجّل الدخول للإرسال الحقيقي.','Demo only: request not sent. Sign in to send to the live service.'], st_fail:['! لم يتأكد الإرسال، اضغط نعم تاني','! Not confirmed as sent, press Yes again'],
    signTitle:['محاكاة موافقة على مستند','Document approval simulation'], headphones:['استخدم سماعة عشان محدش يسمع بياناتك.','Use headphones so others cannot hear your data.'],
    docTitle:['نموذج تجريبي: طلب تحويل','Demo document: transfer request'], docBody:['هذا نص توضيحي تجريبي فقط، وليس طلب تحويل حقيقيًا.','This is sample text for demonstration only, not a real transfer request.'],
    read:['🔊 اقرأ المستند','🔊 Read the document'], stop:['أوقف الصوت','Stop audio'], agree:['سمعت النص التجريبي؛ تابع للمحاكاة','I heard the demo text; continue to simulation'], finger:['تشغيل محاكاة الموافقة (ليست بصمة)','Run approval simulation (not fingerprint)'],
    staff:['اطلب مساعدة موظف','Ask staff for help'], failDemo:['محاكاة فشل العملية','Simulate a demo failure'], sg_start:['اقرأ أو اسمع المستند الأول','Read or listen to the document first'], sg_finger:['اضغط لتشغيل المحاكاة فقط؛ لا توجد بصمة','Press to run the simulation only; no fingerprint is used'], sg_wait:['جاري تشغيل المحاكاة...','Running demo simulation...'],
    sg_ok:['✓ اكتملت المحاكاة فقط','✓ Demo simulation completed only'], sg_fail:['فشلت المحاكاة؛ لم يتم التحقق من الهوية.','Simulation failed; identity was not verified.'], sg_staff:['توجه لموظف البنك. لم تتم الموافقة.','Please see a staff member. Not approved.'], sg_demoOk:['اكتملت المحاكاة فقط؛ لم تتم الموافقة.','Demo simulation completed only; not approved.'], sg_demoFail:['فشلت المحاكاة؛ لم تتم الموافقة.','Demo simulation failed; not approved.'],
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
