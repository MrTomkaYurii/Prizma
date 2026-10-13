// Дрібні помічники для Blazor (JS interop): завантаження файлу, копіювання, друк, Ctrl+K.
window.prizma = {
    // Завантажити текстовий файл (CSV) без звернення до сервера
    download(name, content, mime) {
        const blob = new Blob(["﻿" + content], { type: mime || "text/csv;charset=utf-8" }); // BOM — щоб Excel прочитав кирилицю
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download = name;
        document.body.appendChild(a);
        a.click();
        setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 0);
    },
    async copy(text) {
        try { await navigator.clipboard.writeText(text); return true; } catch { return false; }
    },
    print() { window.print(); },
    async share(title, url) {
        if (navigator.share) { try { await navigator.share({ title, url }); return true; } catch { return false; } }
        return false;
    },
};

// Ctrl+K (⌘K) — фокус на глобальний пошук у шапці; фізична клавіша — працює й в українській розкладці
document.addEventListener("keydown", e => {
    if ((e.ctrlKey || e.metaKey) && e.code === "KeyK") {
        const s = document.getElementById("pz-global-search");
        if (s) { e.preventDefault(); s.focus(); s.select(); }
    }
});
