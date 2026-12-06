# v5 प्रारंभिक सुरक्षा सुधारणा: V4 फोन रिमोट + प्रत्येक remote कृतीची पुष्टी

## इन्स्टॉल (Windows)
1. Python 3.10+ ("Add to PATH" आणि "tcl/tk" निवडलेले).
2. ZIP कायमच्या फोल्डरमध्ये Extract करा.
3. `install.bat` चालवा; प्रत्येक परवानगीला y किंवा n.
4. `start_panel.bat` किंवा Desktop shortcut. पॅनल डाव्या वरच्या कोपऱ्यात येते.

पॅनल: ON/OFF, चॅट, Settings, लहान करा. खिडकी बंद केल्यास सहाय्यक बंद होतो.

## फोन (Android)
1. PC आणि फोन एकाच घरच्या Wi-Fi वर.
2. Settings मध्ये रिमोट (हवे असल्यास स्क्रीन आणि माउस) चालू करा.
3. पॅनलवरील पत्ता फोनच्या Chrome मध्ये उघडा आणि कोड भरा.
4. Chrome मेनू > "Add to Home screen" ने shortcut बनवा.
5. Windows Firewall विचारल्यास फक्त **Private network** ला परवानगी द्या.

हे APK नाही; ब्राउझरमधील वेब ॲप आहे. स्क्रीन सुमारे काही सेकंदांनी बदलते (live video नाही).

## सुरक्षा (V5 प्रारंभिक सुधारणा)
- Pairing secret आता 256-bit random आहे.
- स्क्रीन पाहणे, AI आदेश, माउस, कीबोर्ड आणि टायपिंगपूर्वी ब्राउझरमध्ये स्वतंत्र पुष्टी विचारली जाते.
- सर्व्हरकडून `approved: true` नसलेली रिमोट कृती नाकारली जाते.
- कनेक्शन अजूनही encrypted नाही (HTTP). सार्वजनिक/ऑफिसच्या सामायिक Wi-Fi वर रिमोट चालू करू नका.
- router वर port forwarding करू नका; इंटरनेटवर उघडू नका.
- कोड कोणाला देऊ नका. काम झाल्यावर रिमोट बंद करा.
- माउस-कीबोर्ड परवानगी दिल्यास फोनवरून PC वरील काहीही करता येते (terminal उघडणेही).
- PowerShell/CMD बंद ठेवा; चालू केल्यास command नीट वाचूनच "हो" म्हणा.

## नवीन आदेश
`click`, `double click`, `right click`, `scroll down`, `press enter`, `press copy`,
`powershell Get-Date`, `cmd dir`

## Uninstall
Desktop shortcut आणि प्रकल्प फोल्डर डिलीट करा.

---

# AI ऑफिस सहाय्यक v3: InDesign + 20 एजंट

| # | एजंट | काम |
|--|--|--|
|1|coreldraw|नवीन फाइल, मजकूर, फोटो, PDF|
|2|windows|परवानगी यादीतील ॲप, settings, lock|
|3|files|फोल्डर तयार करणे, फाइल शोध|
|4|chrome|वेबसाइट उघडणे|
|5|search|Google, YouTube शोध|
|6|whatsapp|मसुदा (Send तुम्ही दाबा)|
|7|email|मसुदा|
|8|word|नवीन Word फाइल|
|9|excel|तक्ता व बेरीज (CSV)|
|10|powerpoint|स्लाइड्स|
|11|typing|मजकूर सेव्ह व clipboard|
|12|newswriter|दिलेल्या तथ्यांवर बातमी*|
|13|article|लेख मसुदा*|
|14|translator|भाषांतर*|
|15|proofreader|शुद्धलेखन*|
|16|notepad|नोंद उघडणे|
|17|screenshot|स्क्रीन फोटो|
|18|system|संगणक माहिती|
|19|calculator|गणित|
|20|planner|कामांची यादी|

\* LLM आवश्यक. नवीन फाइल `output` फोल्डरमध्ये तयार होतात.

## LLM शिवाय आदेश
`google हवामान`, `youtube भजन`, `open notepad`, `open google.com`, `type नमस्कार`,
`whatsapp 9XXXXXXXXX उद्या भेटू`, `calc 25*4`, `todo बिल भरणे`, `यादी`, `screenshot`, `system info`

इतर सर्व एजंट (Word, Excel, CorelDRAW इ.) वापरण्यासाठी LLM जोडा.

## मर्यादा
- कोणतेही ML मॉडेल train केलेले नाही; समजण्यासाठी तुम्ही जोडलेला LLM वापरला जातो.
- एजंट स्क्रीन पाहून निर्णय घेत नाहीत; माउस/कीबोर्ड फक्त तुमच्या आदेशानुसार चालतो.
- CorelDRAW X6 साठी config.json मध्ये corel_version 16.
- Word, PowerPoint, CorelDRAW संगणकावर स्थापित असणे आवश्यक.
- ॲप उघडत नसल्यास config.json मधील `apps` मध्ये त्याचा पूर्ण पत्ता लिहा.
- ऑनलाइन LLM वापरल्यास तुमचा आदेश व मजकूर त्या सेवेकडे जातो.

---

# InDesign वृत्त AI सहाय्यक (प्राथमिक आवृत्ती)

## सुरू करणे
1. Python 3.10+ स्थापित करा ("Add to PATH" निवडा). इतर pip पॅकेज लागत नाही.
2. InDesign उघडा आणि पेजची **चाचणी प्रत** उघडा (मूळ फाइल नको).
3. `start_windows.bat` वर डबल-क्लिक करा (Mac: `python3 server.py`).
4. Chrome मध्ये http://127.0.0.1:8765 उघडा (port बदलल्यास .bat मध्येही बदला).

InDesign शिवाय सराव करण्यासाठी config.json मध्ये `"mock_mode": true` करा.

## AI मॉडेल जोडणे
- llm_model रिकामे असल्यास फक्त साधे नियम चालतात.
- स्थानिक: Ollama स्थापित करा, मॉडेल डाउनलोड करा, त्याचे नाव `llm_model` मध्ये लिहा.
- ऑनलाइन (OpenAI-compatible): `llm_provider`: "openai", तसेच llm_url, llm_model, llm_api_key भरा. API वापरास शुल्क लागू शकते.
- API key असलेली config.json कोणाला पाठवू नका.

## टेम्पलेट तयार करणे (महत्त्वाचे)
InDesign मध्ये Window > Utilities > Script Label उघडा. फ्रेम निवडून लेबल द्या:
`main_headline`, `sub_headline`, `body`, `image`.
लेबल नसल्यास हेडलाईन/बातमी/फोटो लावताना नवीन फ्रेम तयार होते.

## फॉन्ट
मजकूर Unicode असावा. config.json मधील `font_family` मध्ये "Regular" style असलेला Unicode देवनागरी फॉन्ट लिहा.
Shree-Lipi / Kruti Dev मधील जुना मजकूर आधी Unicode मध्ये रूपांतरित करा.

## अनेक बातम्या (नवीन)
- `inbox` फोल्डरमध्ये `1.txt`, `1.jpg`, `2.txt`, `2.jpg` अशा फाइल ठेवा. txt ची पहिली ओळ हेडलाईन, बाकी बातमी. UTF-8 मध्ये सेव्ह करा.
- क्रमांक 1 साठी पेस्ट केलेली बातमी आणि अपलोड केलेला फोटो प्राधान्याने वापरला जातो. फोल्डरमधील 1 नंबरचा फोटो हवा असल्यास अपलोड करू नका (अपलोड विसरण्यासाठी सर्व्हर पुन्हा सुरू करा).
- क्रमांक 2 पासून टेम्पलेटमध्ये लेबल आवश्यक: `main_headline_2`, `body_2`, `image_2`.
- नवीन अंकापूर्वी जुन्या inbox फाइल काढा.

## तुमच्या Paragraph Styles (नवीन)
config.json मधील `styles` मध्ये InDesign मधील नाव लिहा (style group बाहेरील). रिकामे ठेवल्यास font_family व size वापरले जातात. config बदलल्यावर सर्व्हर पुन्हा सुरू करा.

## आदेश उदाहरणे
- 1 no page la main headline lav
- पेज १ वर उजव्या बाजूला फोटो लावा
- page 1 news 4 column
- headline size 60
- page 1 headline 2 lav
- page 1 photo 2 wrap
- undo / save / pdf

## तपासणी
`python -m unittest discover tests`


## V5 Internet Remote Portal स्थिती
ही ZIP अद्याप LAN-only आहे. इंटरनेटवर वापरण्यासाठी स्वतंत्र HTTPS Cloud Relay, सुरक्षित browser login, device pairing/revocation, server-side approval queue आणि audit log जोडणे आवश्यक आहे. Render free service sleep होऊ शकते; त्यामुळे कायम live screen streaming ची हमी नाही. PC वर port forwarding करू नका.


## Secure Remote Desktop (Internet V1)

### काय मिळेल
- मोबाईल browser मध्ये PC चा screen preview (साधारण 1–2 सेकंदांनी नवीन frame).
- स्क्रीनवर pointer हलवणे आणि tap/click; right/middle click, scroll, निवडक keys आणि text typing.
- Session सुरू करण्यासाठी PC terminal वर YES आवश्यक.
- प्रत्येक click, key, type आणि scroll साठी PC terminal वर पुन्हा YES आवश्यक. Pointer movement मंजूर session मध्ये चालतो.
- PC terminal बंद केल्यास agent थांबतो; मोबाईलमधील Stop Session बटण session बंद करते.

### Render व Windows सेटअप
1. GitHub वरील नवीन commit Render वर deploy होऊ द्या. Portal आता login मागतो; Render मधील \`OWNER_USERNAME\`, \`OWNER_PASSWORD\`, \`DEVICE_TOKEN\`, \`SESSION_SECRET\` सेट असणे आवश्यक. \`SESSION_SECRET\` किमान 32 characters असावा. जुने \`DEVICE_TOKEN\` बदलू नका; तोच Windows PC वर वापरा.
2. Windows PC वर project ची नवीनतम ZIP/clone घ्या. Python 3.10+ असावा.
3. Windows Environment Variables मध्ये \`CLOUD_RELAY_URL\` = \`https://ai-office-agent-v5-remote-portal.onrender.com\` आणि \`CLOUD_DEVICE_TOKEN\` = Render मधील \`DEVICE_TOKEN\` ची तीच value सेट करा. Secret chat मध्ये पाठवू नका.
4. \`start_remote_desktop.bat\` चालवा. पहिल्यांदा आवश्यक Python packages install होतील.
5. Terminal उघडे ठेवा. मोबाईलवर portal उघडा, Owner login करा, \`PC Screen सुरू करा\` दाबा. Windows terminal वर session साठी \`YES\` द्या.
6. मोबाईलवर स्क्रीन tap करा किंवा text/key/scroll controls वापरा. प्रत्येक click/key/type/scroll आधी Windows terminal वर त्या कृतीला \`YES\` द्या.
7. पूर्ण झाल्यावर \`Session बंद करा\` दाबा आणि Windows terminal बंद करा.

### महत्त्वाच्या मर्यादा व सुरक्षा
- हा पहिला low-bandwidth screen relay आहे; WebRTC नाही. Smooth 30/60 FPS video, audio, multi-monitor selection आणि drag-and-drop अद्याप नाहीत.
- Render Free service sleep/restart झाल्यास stream/queue थांबू शकते; queue/frame memory मध्येच असते.
- PC agent फक्त HTTPS relay ला outbound connection करतो. Router port forwarding किंवा Windows Firewall public inbound port उघडू नका.
- Owner login password आणि device token कोणालाही देऊ नका. Shared/public device वरून logout करा.
- Pointer movement मंजूर session दरम्यान परवानगीने चालतो; click, keyboard, typing आणि scroll साठी PC-side YES आवश्यक आहे.
- संवेदनशील password/OTP टाइप करू नका. PC वर दिसणाऱ्या प्रत्येक स्क्रीनमध्ये गोपनीय माहिती असू शकते.
- या आवृत्तीची प्रत्यक्ष Windows PC व मोबाईलवर end-to-end चाचणी करणे आवश्यक आहे.
