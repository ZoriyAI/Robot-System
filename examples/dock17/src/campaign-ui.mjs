import { CAMPAIGN_TITLE, CHAPTERS, INTRODUCTION, EPILOGUE, chapterUnlocked } from "./campaign.mjs";

export function createCampaignUI({root, language, getProgress, asset, onBack, onChoose, onStart, onWatched}) {
    const ru = language === "ru";
    const choose = (r, e) => ru ? r : e;
    const local = copy => copy[ru ? "ru" : "en"];
    let scene = null;
    let video;
    const labels = {
        back:choose("Назад","Back"), intro:choose("Смотреть заставку","Watch the opening"),
        ending:choose("Смотреть финал","Watch the ending"),
        start:choose("На старт","Start mission"), continue:choose("К главам","Chapters"),
        locked:choose("Закрыта","Locked"), complete:choose("Пройдена","Complete"),
    };

    function element(tag, text, className) {
        const node = document.createElement(tag);
        if (text) node.textContent = text;
        if (className) node.className = className;
        return node;
    }
    function button(text, run, className) {
        const control = element("button", text, className);
        control.type = "button";
        control.addEventListener("click", run);
        return control;
    }
    function frame(title) {
        stop();
        const sheet = element("div", "", "sheet story-sheet");
        const heading = element("h2", local(title));
        heading.id = "campaign-heading";
        heading.tabIndex = -1;
        sheet.append(heading);
        root.replaceChildren(sheet);
        return {sheet, heading};
    }
    function list() {
        scene = null;
        const {sheet, heading} = frame(CAMPAIGN_TITLE);
        const state = getProgress();
        sheet.append(element("p", choose("Спасите буксир «Кедр» и зажгите навигационные маяки Дока‑17.",
            "Bring the tug Cedar home by lighting Dock‑17's navigation beacons.")));
        const actions = element("div", "", "story-actions");
        actions.append(button(labels.intro, () => show(INTRODUCTION), !state.watched && "primary"));
        if (state.completed.length === CHAPTERS.length) {
            actions.append(button(labels.ending, () => show(EPILOGUE)));
        }
        sheet.append(actions);
        const steps = element("ol", "", "story-chapters");
        for (const chapter of CHAPTERS) {
            const row = element("li");
            const cleared = state.completed.includes(chapter.id);
            const allowed = chapterUnlocked(state, chapter.id);
            const action = button(local(chapter.title), () => onChoose(chapter));
            action.disabled = !allowed;
            action.dataset.chapter = chapter.id;
            row.append(action, element("span", cleared ? labels.complete : allowed ? local(chapter.objective) : labels.locked));
            steps.append(row);
        }
        sheet.append(steps, button(labels.back, onBack));
        heading.focus({preventScroll:true});
    }

    function show(item) {
        scene = item;
        const {sheet, heading} = frame(item.title);
        const image = asset(item.image);
        const clip = asset(item.video);
        if (clip) {
            video = element("video");
            video.playsInline = true;
            video.controls = true;
            video.preload = "metadata";
            video.src = clip;
            video.poster = image ?? "";
            video.setAttribute("aria-label", local(item.title));
            if (item.id === "intro" && item.text) {
                const track = document.createElement("track");
                track.kind = "captions";
                track.label = ru ? "Русский" : "English";
                track.srclang = language;
                track.default = true;
                track.src = asset("intro." + language + ".vtt");
                video.append(track);
            }
            if (item.id === "intro") video.addEventListener("ended", onWatched, {once:true});
            sheet.append(video);
        } else if (image) {
            const still = element("img");
            still.src = image;
            still.alt = "";
            sheet.append(still);
        }
        if (item.text) {
            const transcript = element("details", "", "story-transcript");
            transcript.open = !clip || item.id === "epilogue";
            transcript.append(element("summary", choose("Текст сцены", "Scene transcript")));
            for (const text of item.text) transcript.append(element("p", local(text)));
            sheet.append(transcript);
        } else {
            sheet.append(element("p", local(item.briefing)), element("p", local(item.objective), "story-objective"),
                element("p", local(item.advice)));
        }
        const actions = element("div", "", "story-actions");
        if (!item.text) actions.append(button(labels.start, () => onStart(item), "primary"));
        actions.append(button(item.text ? labels.continue : labels.back, () => {
            if (item.id === "intro") onWatched();
            list();
        }));
        sheet.append(actions);
        heading.focus({preventScroll:true});
    }
    function stop() {
        if (!video) return;
        video.pause();
        video = null;
    }
    root.addEventListener("keydown", event => {
        if (event.key === "Escape") {
            if (scene) list();
            else onBack();
            event.stopPropagation();
            return;
        }
        if (event.key !== "Tab") return;
        const focusable = [...root.querySelectorAll("button:not(:disabled), summary, video[controls]")];
        const edge = event.shiftKey ? focusable[0] : focusable.at(-1);
        if (document.activeElement !== edge) return;
        event.preventDefault();
        (event.shiftKey ? focusable.at(-1) : focusable[0])?.focus();
    });
    return { list, show, stop };
}
