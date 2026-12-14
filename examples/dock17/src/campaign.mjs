const line = (ru, en) => ({ ru, en });

export const CAMPAIGN_TITLE = line("Последний маяк", "The Last Beacon");
export const INTRODUCTION = {
    id: "intro",
    title: CAMPAIGN_TITLE,
    image: "intro.webp",
    video: "intro.mp4",
    text: [
        line("Тень планеты накрывает Док‑17. На диспетчерском экране один за другим гаснут навигационные маяки.",
            "The planet's shadow crosses Dock‑17. On the control board, the navigation beacons go dark one by one."),
        line("«Мира, вы меня слышите? У меня на борту люди. Я не вижу вход в док».",
            "‘Mira, do you copy? I've got people aboard. I can't see the dock entrance.’"),
        line("«Слышу, „Кедр“. Пилот „Искры“, у нас осталась гоночная частота. Подними маяки кольцами вдоль трассы. Начни с орбитального».",
            "‘We hear you, Cedar. Iskra pilot, the racing frequency is still live. Use the rings to bring the beacons back. Start in Orbit.’"),
    ],
};
export const CHAPTERS = [
    {
        id:"signal", track:"orbital", mode:"trial", laps:1, opponents:0, ringsRequired:1,
        title:line("Ответ из темноты", "A Voice in the Dark"),
        objective:line("Заверши круг и пройди через любое сигнальное кольцо.", "Finish one lap and fly through any signal ring."),
        advice:line("Выстрой линию до входа в кольцо. На дальней прямой есть второе кольцо.", "Line up early. There is a second ring on the back straight."),
        briefing:line("Мира: «Гоночные кольца ещё работают. Подлетишь достаточно близко — первое из них вернёт нам голос „Кедра“».",
            "Mira: ‘The racing rings still work. Get close enough to one and we'll hear Cedar again.’"),
        success:line("«Кедр» ответил. Потерялся не буксир: погас весь подход к Доку. Нужно доставить новый передатчик на Ретранслятор.",
            "Cedar answered. The entire approach has gone dark. The Relay needs a replacement transmitter."),
        image:"intro.webp",
    },
    {
        id:"relay", track:"relay", mode:"race", laps:2, opponents:3, difficulty:"rookie", positionRequired:3,
        title:line("Передай импульс", "Pass the Pulse"),
        objective:line("Доставь передатчик за два круга. Финишируй в первой тройке из четырёх.", "Deliver the transmitter in two laps. Finish in the top three of four."),
        advice:line("Притормози перед виражом и разгоняйся на выходе. Кольца дают короткий импульс.", "Brake before turning and accelerate out. Rings give you a short speed burst."),
        briefing:line("Нова: «Думал, мы снова делим призовые. Держись за мной до виража, там обгонишь. Передатчик нужен нам всем».",
            "Nova: ‘Thought we were racing for the purse again. Stay behind me until the bend, then pass. We all need that transmitter.’"),
        success:line("Ретранслятор ожил. Нова перенаправляет его в затмение и открывает последний участок. «Кедр» слышит нас, но ему ещё некуда вести корабль.",
            "Relay is back. Nova points it through the eclipse and opens the last section. Cedar can hear us. The ship still needs an approach path."),
        image:"relay.webp", video:"relay.mp4",
    },
    {
        id:"eclipse", track:"eclipse", mode:"race", laps:2, opponents:3, difficulty:"rookie", ringsRequired:2,
        title:line("Коридор домой", "The Way Home"),
        objective:line("Пройди через два кольца за два круга и закончи заезд. Место на финише свободное.", "Fly through two rings across two laps and finish. Any position counts."),
        advice:line("Одно и то же кольцо засчитывается на каждом круге. Если нужна точность, оставь ускорение на выход из петли.", "A ring counts again on the next lap. Save boost for the loop exit when you need precision."),
        briefing:line("Мира: «Передам „Кедру“ координаты входа, как только приму оба сигнала». Нова: «Я подсвечу выход из петли. Дальше ведёшь ты».",
            "Mira: ‘I'll send Cedar the approach coordinates when I receive both signals.’ Nova: ‘I'll light the loop exit. Take it from there.’"),
        success:line("Маяки синхронизированы. «Кедр» вошёл в док. Мира убирает аварийное расписание, а Нова открывает трассу на первую ночную гонку.",
            "The beacons synchronize. Cedar docks. Mira clears the emergency schedule, and Nova opens the track for the first night race."),
        image:"eclipse.webp", video:"eclipse.mp4",
    },
];
export const EPILOGUE = {
    id:"epilogue", title:line("Док принимает", "Docking Confirmed"),
    image:"epilogue.webp", video:"epilogue.mp4",
    text:[
        line("«Кедр» садится. За стеклом причала загораются окна: пассажиры добрались домой.",
            "Cedar touches down. The berth lights come on. The passengers are home."),
        line("Нова: «На финише ты мне ещё должен реванш». Мира: «Трасса ваша. С возвращением».",
            "Nova: ‘You still owe me a rematch.’ Mira: ‘The track is yours. Welcome home.’"),
    ],
};

export function chapterById(id) {
    return CHAPTERS.find(chapter => chapter.id === id);
}

export function normalizeCampaign(raw) {
    const completed = [];
    for (const chapter of CHAPTERS) {
        if (raw?.completed?.[completed.length] !== chapter.id) break;
        completed.push(chapter.id);
    }
    return { completed, watched: raw?.watched === true };
}

export function chapterUnlocked(campaign, id) {
    const index = CHAPTERS.findIndex(chapter => chapter.id === id);
    return index >= 0 && index <= campaign.completed.length;
}

export function campaignOutcome(campaign, id, receipt) {
    const chapter = chapterById(id);
    if (!chapter || !chapterUnlocked(campaign, id) || !receipt.finished ||
        receipt.trackId !== chapter.track || receipt.laps !== chapter.laps || receipt.mode !== chapter.mode) {
        return { campaign, passed:false, unlocked:null };
    }
    const passed = chapter.ringsRequired ? receipt.ringHits >= chapter.ringsRequired : receipt.position <= chapter.positionRequired;
    if (!passed || campaign.completed.includes(id)) return { campaign, passed, unlocked:null };
    const completed = [...campaign.completed, id];
    return { campaign:{...campaign, completed}, passed, unlocked:CHAPTERS[completed.length]?.id ?? "epilogue" };
}
