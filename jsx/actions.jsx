// InDesign ExtendScript क्रिया. फ्रेम ओळखण्यासाठी Script Label वापरतो.
var NAMES = {main_headline: "मुख्य शीर्षक", sub_headline: "उपशीर्षक", body: "बातमी", image: "फोटो"};

function labelFor(t, target) {
    return t.slot > 1 ? target + "_" + t.slot : target;
}

function getPage(doc, n) {
    if (n > doc.pages.length) throw new Error("पेज " + n + " नाही");
    return doc.pages[n - 1];
}

function area(page) { // [y1, x1, y2, x2] मार्जिनच्या आत
    var b = page.bounds, m = page.marginPreferences;
    var left = m.left, right = m.right;
    if (page.side == PageSideOptions.LEFT_HAND) { left = m.right; right = m.left; }
    return [b[0] + m.top, b[1] + left, b[2] - m.bottom, b[3] - right];
}

function boundsFor(page, target, position) {
    var a = area(page), h = a[2] - a[0], w = a[3] - a[1];
    var r;
    if (target == "main_headline") r = [a[0], a[1], a[0] + h * 0.10, a[3]];
    else if (target == "sub_headline") r = [a[0] + h * 0.11, a[1], a[0] + h * 0.16, a[3]];
    else r = [a[0] + h * 0.18, a[1], a[0] + h * 0.55, a[3]];
    var height = r[2] - r[0];
    if (position == "left") r[3] = a[1] + w * 0.49;
    if (position == "right") r[1] = a[1] + w * 0.51;
    if (position == "center") { r[1] = a[1] + w * 0.2; r[3] = a[3] - w * 0.2; }
    if (position == "top") { r[0] = a[0]; r[2] = a[0] + height; }
    if (position == "bottom") { r[2] = a[2]; r[0] = a[2] - height; }
    if (position == "full") r = a;
    return r;
}

function findItem(doc, t) {
    if (!t.target || t.target == "selection") {
        if (app.selection.length) return app.selection[0];
        throw new Error("कोणती वस्तू? हेडलाईन/बातमी/फोटो सांगा किंवा InDesign मध्ये निवडा");
    }
    var label = labelFor(t, t.target);
    var items = getPage(doc, t.page).allPageItems;
    for (var i = 0; i < items.length; i++)
        if (items[i].label == label) return items[i];
    throw new Error("पेज " + t.page + " वर '" + NAMES[t.target] + "' फ्रेम (Script Label: " + label + ") सापडली नाही");
}

function frameFor(doc, t, target, isImage) {
    var page = getPage(doc, t.page);
    var label = labelFor(t, target);
    var items = page.allPageItems;
    for (var i = 0; i < items.length; i++) {
        if (items[i].label == label) {
            if (t.position) items[i].geometricBounds = boundsFor(page, target, t.position);
            return items[i];
        }
    }
    // क्रमांक 2 पुढील फ्रेम आपोआप केल्यास एकमेकांवर येतील
    if (t.slot > 1) throw new Error("टेम्पलेटमध्ये '" + label + "' लेबलची फ्रेम तयार करा");
    var f = isImage ? page.rectangles.add() : page.textFrames.add();
    f.geometricBounds = boundsFor(page, target, t.position);
    f.label = label;
    return f;
}

function styleText(doc, frame, ctx, target, size, askedSize) {
    var text = frame.parentStory.texts[0];
    var name = ctx.styles[target];
    if (name) {
        var style = doc.paragraphStyles.itemByName(name);
        if (!style.isValid) throw new Error("Paragraph Style सापडली नाही: " + name);
        text.appliedParagraphStyle = style;
        if (askedSize) text.pointSize = askedSize;
        return;
    }
    try { text.appliedFont = app.fonts.itemByName(ctx.font + "\tRegular"); }
    catch (e) { throw new Error("फॉन्ट सापडला नाही: " + ctx.font); }
    text.composer = "Adobe World-Ready Paragraph Composer";
    text.pointSize = size;
    text.leading = Leading.AUTO;
}

function fitText(frame) {
    var text = frame.parentStory.texts[0];
    var size = text.characters[0].pointSize;
    while (frame.overflows && size > 8) { size -= 1; text.pointSize = size; }
    if (frame.overflows) throw new Error("मजकूर फ्रेममध्ये बसत नाही; मजकूर कमी करा किंवा फ्रेम मोठी करा");
}

function doTask(doc, t, ctx) {
    var a = t.action, item, text;
    if (a == "place_headline") {
        var target = t.target == "sub_headline" ? "sub_headline" : "main_headline";
        text = t.text || t.headline;
        if (!text) throw new Error("हेडलाईनचा मजकूर द्या (बातमी बॉक्सची पहिली ओळ)");
        item = frameFor(doc, t, target, false);
        item.contents = text;
        styleText(doc, item, ctx, target, t.size || (target == "main_headline" ? ctx.headlineSize : ctx.headlineSize / 2), t.size);
        fitText(item);
        return NAMES[target] + " पेज " + t.page + " वर लावले";
    }
    if (a == "place_body") {
        text = t.text || t.body;
        if (!text) throw new Error("बातमी बॉक्समध्ये मजकूर पेस्ट करा");
        item = frameFor(doc, t, "body", false);
        item.contents = text.replace(/\r\n|\n/g, "\r");
        styleText(doc, item, ctx, "body", t.size || ctx.bodySize, t.size);
        if (item.overflows) throw new Error("बातमी ठेवली पण मजकूर जास्त आहे (overset)");
        return "बातमी पेज " + t.page + " वर लावली";
    }
    if (a == "place_image") {
        if (!t.image) throw new Error("फोटो अपलोड करा किंवा inbox फोल्डरमध्ये ठेवा");
        var file = new File(t.image);
        if (!file.exists) throw new Error("फोटो फाइल सापडली नाही");
        item = frameFor(doc, t, "image", true);
        item.place(file);
        item.fit(FitOptions.FILL_PROPORTIONALLY);
        item.fit(FitOptions.CENTER_CONTENT);
        return "फोटो पेज " + t.page + " वर लावला";
    }
    if (a == "undo") { doc.undo(); return "शेवटचा बदल मागे घेतला"; }
    if (a == "save") {
        if (!doc.saved) throw new Error("पहिल्यांदा InDesign मध्ये Ctrl+Shift+S ने फाइल सेव्ह करा");
        doc.save();
        return "फाइल सेव्ह केली";
    }
    if (a == "export_pdf") {
        if (!doc.saved) throw new Error("आधी फाइल सेव्ह करा");
        var pdf = new File(doc.fullName.fsName.replace(/\.indd$/i, "") + "_" + new Date().getTime() + ".pdf");
        doc.exportFile(ExportFormat.PDF_TYPE, pdf, false);
        return "PDF तयार: " + pdf.fsName;
    }
    if (a == "paste") { app.activeWindow.activePage = getPage(doc, t.page); app.paste(); return "पेस्ट केले"; }
    if (a == "check_page") {
        var frames = getPage(doc, t.page).textFrames, bad = 0;
        for (var i = 0; i < frames.length; i++) if (frames[i].overflows) bad++;
        if (bad) throw new Error(bad + " फ्रेममध्ये मजकूर बाहेर जातोय (overset)");
        return "पेजवरील मजकूर फ्रेम ठीक आहेत";
    }
    item = findItem(doc, t);
    if (a == "set_size") {
        if (!t.size) throw new Error("साईज सांगा");
        item.parentStory.texts[0].pointSize = t.size;
        return "साईज " + t.size + " केली" + (item.overflows ? " (मजकूर बाहेर जातोय)" : "");
    }
    if (a == "set_columns") {
        if (!t.columns) throw new Error("किती कॉलम?");
        item.textFramePreferences.textColumnCount = t.columns;
        return t.columns + " कॉलम केले";
    }
    if (a == "wrap") {
        item.textWrapPreferences.textWrapMode = TextWrapModes.BOUNDING_BOX_TEXT_WRAP;
        return "text wrap लावला";
    }
    if (a == "fit_text") { fitText(item); return "मजकूर फ्रेममध्ये बसतो"; }
    if (a == "move") {
        if (!t.position) throw new Error("कुठे हलवायचे?");
        item.geometricBounds = boundsFor(getPage(doc, t.page), t.target, t.position);
        return "जागा बदलली";
    }
    if (a == "delete") { item.remove(); return "डिलीट केले"; }
    if (a == "copy" || a == "cut") {
        app.activeWindow.activePage = getPage(doc, t.page);
        app.select(item);
        if (a == "copy") app.copy(); else app.cut();
        return a == "copy" ? "कॉपी केले" : "कट केले";
    }
    throw new Error("अज्ञात क्रिया: " + a);
}

function runTasks(tasks, ctx, resultPath) {
    var lines = [];
    function log(ok, action, msg) { lines.push((ok ? "OK" : "ERR") + "\t" + action + "\t" + String(msg).replace(/[\r\n\t]+/g, " ")); }
    function runAll() {
        var doc = app.activeDocument;
        for (var i = 0; i < tasks.length; i++) {
            try { log(true, tasks[i].action, doTask(doc, tasks[i], ctx)); }
            catch (e) { log(false, tasks[i].action, e.message); break; }
        }
    }
    try {
        if (!app.documents.length) throw new Error("InDesign मध्ये कोणतीही फाइल उघडी नाही");
        // undo स्वतंत्रपणे; बाकी सर्व काम एका Ctrl+Z मध्ये मागे घेता येते
        if (tasks.length == 1 && tasks[0].action == "undo") runAll();
        else app.doScript(runAll, ScriptLanguage.JAVASCRIPT, undefined, UndoModes.ENTIRE_SCRIPT, "AI Agent");
    } catch (e) { log(false, "start", e.message); }
    var f = new File(resultPath);
    f.encoding = "UTF-8";
    f.open("w");
    f.write(lines.join("\n"));
    f.close();
}
