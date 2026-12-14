import { BIKE_CATALOG, UPGRADE_CATALOG, getBikeStats, quoteBike, quoteUpgrade } from './garage-economy.mjs';

const TEXT = {
    en: {
        garage: 'Garage', back: 'Back', credits: 'Credits', owned: 'Owned', equipped: 'Equipped',
        equip: 'Equip bike', buy: 'Buy bike', locked: 'Not owned', upgrades: 'Tuning shop',
        tuneHelp: 'Parts install on this bike. Each purchase adds one level.',
        stats: 'Performance', statHelp: 'Physics multipliers. 1.00× is the standard Iskra. Changes compare with your equipped bike.',
        stock: 'Stock', level: 'Level', installed: 'Installed', maximum: 'Fully upgraded',
        install: 'Buy & install', ownFirst: 'Buy this bike to tune it.', need: amount => `Need ${amount} more credits`,
        confirm: 'Confirm purchase', cancel: 'Cancel', spend: (amount, name) => `Spend ${amount} credits on ${name}?`,
        balanceAfter: amount => `Balance after purchase: ${amount} credits`,
        bikePurchase: 'The bike joins your garage. Equip it when you are ready.',
        partPurchase: 'This part will be installed on this bike.',
        saved: 'Garage updated.', failed: 'Purchase could not be completed. Try again.', working: 'Updating garage…',
        chooseCourse: 'Choose course', selected: 'Selected', selectCourse: 'Select course',
        topSpeed: 'Top speed', thrust: 'Acceleration', grip: 'Grip', braking: 'Braking', boost: 'Boost', cooling: 'Cooling',
        preview: 'Bike preview', next: 'Next level', noChanges: 'No change', bikes: 'Choose a bike',
    },
    ru: {
        garage: 'Гараж', back: 'Назад', credits: 'Кредиты', owned: 'Куплен', equipped: 'Выбран',
        equip: 'Выбрать байк', buy: 'Купить байк', locked: 'Не куплен', upgrades: 'Мастерская',
        tuneHelp: 'Детали устанавливаются на этот байк. Покупка добавляет один уровень.',
        stats: 'Характеристики', statHelp: 'Множители физики. 1,00× — стандартная Iskra. Разница показана с выбранным байком.',
        stock: 'Стандарт', level: 'Уровень', installed: 'Установлен', maximum: 'Максимальный уровень',
        install: 'Купить и установить', ownFirst: 'Чтобы менять детали, купите этот байк.', need: amount => `Не хватает ${amount} кредитов`,
        confirm: 'Подтвердить покупку', cancel: 'Отмена', spend: (amount, name) => `Потратить ${amount} кредитов на ${name}?`,
        balanceAfter: amount => `После покупки: ${amount} кредитов`,
        bikePurchase: 'Байк останется в гараже. Выберите его, когда будете готовы.',
        partPurchase: 'Деталь будет установлена на этот байк.',
        saved: 'Гараж обновлён.', failed: 'Не удалось завершить покупку. Попробуйте ещё раз.', working: 'Обновляем гараж…',
        chooseCourse: 'Выбор трассы', selected: 'Выбрана', selectCourse: 'Выбрать трассу',
        topSpeed: 'Макс. скорость', thrust: 'Разгон', grip: 'Сцепление', braking: 'Тормоза', boost: 'Форсаж', cooling: 'Охлаждение',
        preview: 'Обзор байка', next: 'Следующий уровень', noChanges: 'Без изменений', bikes: 'Выбор байка',
    },
};
const STAT_KEYS = ['topSpeed', 'thrust', 'grip', 'braking', 'boost', 'cooling'];
const DEFAULT_COURSES = [
    { id: 'orbital', name: 'Orbital' }, { id: 'relay', name: 'Relay' }, { id: 'eclipse', name: 'Eclipse' },
];
const escape = value => String(value ?? '').replace(/[&<>"']/g, char => ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'}[char]));

/**
 * UI adapter. Profile ownership, persistence and physics belong to the caller.
 * @param {{root: HTMLElement, courseRoot?: HTMLElement, language?: string|(()=>string),
 * getProfile: ()=>object, actions: {purchaseBike: (id:string)=>Promise<object>|object,
 * selectBike: (id:string)=>Promise<object>|object, purchaseUpgrade: (bikeId:string,key:string)=>Promise<object>|object},
 * assets?: object, onClose?: (panel:string)=>void, onPreview?: (id:string|null)=>void,
 * onCourseSelect?: (id:string)=>void, courseId?: string|(()=>string), courses?: object[]}} options
 */
export function createGarageUI(options) {
    const { root, courseRoot, getProfile, actions, assets = {}, onClose, onPreview, onCourseSelect } = options;
    if (!root || typeof getProfile !== 'function') throw new TypeError('Garage UI requires root and getProfile');
    let language = options.language ?? 'en';
    let selectedBikeId = getProfile().selectedBikeId;
    let busy = false, notice = '', noticeError = false, pending = null;
    const locale = () => (typeof language === 'function' ? language() : language) === 'ru' ? 'ru' : 'en';
    const t = () => TEXT[locale()];
    const local = value => typeof value === 'object' && value !== null ? value[locale()] ?? value.en ?? '' : value ?? '';
    const number = value => new Intl.NumberFormat(locale(), { maximumFractionDigits: 0 }).format(value);
    const factor = value => `${new Intl.NumberFormat(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(value)}×`;
    const delta = value => `${value > 0 ? '+' : '−'}${new Intl.NumberFormat(locale(), { minimumFractionDigits: 2, maximumFractionDigits: 2 }).format(Math.abs(value))}`;
    const disabled = value => value ? 'disabled' : '';
    const bikeById = id => BIKE_CATALOG.find(bike => bike.id === id);
    const missing = price => t().need(number(Math.max(0, price - getProfile().credits)));
    const bikeLabel = bike => escape(local(bike.name));
    const stateLabel = (profile, bikeId) => profile.selectedBikeId === bikeId ? t().equipped : profile.bikes[bikeId].owned ? t().owned : t().locked;

    root.classList.add('garage-screen');
    root.setAttribute('role', 'dialog');
    root.setAttribute('aria-modal', 'true');
    root.setAttribute('aria-labelledby', 'garage-heading');
    if (courseRoot) {
        courseRoot.classList.add('garage-screen', 'course-screen');
        courseRoot.setAttribute('role', 'dialog');
        courseRoot.setAttribute('aria-modal', 'true');
        courseRoot.setAttribute('aria-labelledby', 'course-heading');
    }

    function statRows(stats, comparison) {
        return STAT_KEYS.map(key => {
            const change = stats[key] - comparison[key];
            return `<div class="garage-stat"><dt>${escape(t()[key])}</dt><dd><strong>${factor(stats[key])}</strong><span class="garage-delta ${change < -.0001 ? 'is-negative' : ''}">${Math.abs(change) > .0001 ? escape(delta(change)) : '—'}</span></dd></div>`;
        }).join('');
    }

    function upgradeRow(upgrade, profile, bike) {
        const quote = quoteUpgrade(profile, bike.id, upgrade.id);
        const level = profile.bikes[bike.id].levels[upgrade.id];
        const maxed = level >= upgrade.maxLevel;
        const owned = profile.bikes[bike.id].owned;
        let changes = '';
        if (!maxed) {
            const candidate = { ...profile, bikes: { ...profile.bikes, [bike.id]: {
                ...profile.bikes[bike.id], owned: true, levels: { ...profile.bikes[bike.id].levels, [upgrade.id]: level + 1 },
            } } };
            const current = getBikeStats(profile, bike.id), next = getBikeStats(candidate, bike.id);
            changes = STAT_KEYS.filter(key => Math.abs(next[key] - current[key]) > .0001).map(key => {
                const change = next[key] - current[key];
                return `<span class="${change < 0 ? 'is-negative' : 'is-positive'}">${escape(t()[key])} ${escape(delta(change))}</span>`;
            }).join('');
        }
        const price = quote.price ?? upgrade.prices[level];
        const reason = !owned ? t().ownFirst : maxed ? t().maximum : !quote.ok ? missing(price) : '';
        return `<article class="garage-upgrade" aria-labelledby="part-${escape(upgrade.id)}">
            <div class="garage-part-copy"><h4 id="part-${escape(upgrade.id)}">${escape(local(upgrade.name))}</h4>
                <p>${escape(local(upgrade.description))}</p>
                <p class="garage-level">${level === 0 ? t().stock : `${t().installed} · ${t().level} ${level}`} <span>${level} / ${upgrade.maxLevel}</span></p>
                ${changes ? `<div class="garage-part-deltas" aria-label="${escape(t().next)}">${changes}</div>` : ''}
                ${upgrade.tradeoff ? `<p class="garage-tradeoff">${escape(local(upgrade.tradeoff))}</p>` : ''}
            </div>
            <div class="garage-part-action">${!maxed ? `<strong class="garage-price">${number(price)} <small>Cr</small></strong>` : ''}
                <button type="button" data-garage-action="upgrade" data-upgrade="${escape(upgrade.id)}" data-garage-focus="upgrade-${escape(upgrade.id)}" ${disabled(busy || !owned || !quote.ok || maxed)}>${maxed ? t().maximum : t().install}</button>
                ${reason ? `<span class="garage-reason">${escape(reason)}</span>` : ''}
            </div>
        </article>`;
    }

    function render() {
        if (pending) { root.querySelector('dialog')?.close(); pending = null; }
        const focusKey = root.contains(document.activeElement) ? document.activeElement.dataset.garageFocus : null;
        const scrollTop = root.querySelector('.garage-body')?.scrollTop ?? 0;
        const profile = getProfile();
        const bike = bikeById(selectedBikeId) ?? bikeById(profile.selectedBikeId) ?? BIKE_CATALOG[0];
        selectedBikeId = bike.id;
        const owned = profile.bikes[bike.id].owned;
        const equipped = profile.selectedBikeId === bike.id;
        const quote = quoteBike(profile, bike.id);
        const image = assets[bike.id]?.image;
        root.innerHTML = `<div class="garage-shell">
            <header class="garage-header"><button type="button" class="garage-back" data-garage-action="close" data-garage-focus="close">${t().back}</button>
                <h2 id="garage-heading" tabindex="-1">${t().garage}</h2>
                <div class="garage-wallet"><span>${t().credits}</span><strong>${number(profile.credits)} <small>Cr</small></strong></div>
            </header>
            <div class="garage-body"><div class="garage-showroom">
                <nav class="garage-bikes" role="tablist" aria-label="${escape(t().bikes)}">${BIKE_CATALOG.map(item => `<button type="button" role="tab" id="garage-tab-${escape(item.id)}" aria-controls="garage-bike-panel" aria-selected="${item.id === bike.id}" tabindex="${item.id === bike.id ? '0' : '-1'}" data-garage-action="preview" data-bike="${escape(item.id)}" data-garage-focus="bike-${escape(item.id)}"><strong>${bikeLabel(item)}</strong><span>${escape(stateLabel(profile, item.id))}${!profile.bikes[item.id].owned ? ` · ${number(item.price)} Cr` : ''}</span></button>`).join('')}</nav>
                <section id="garage-bike-panel" class="garage-bike-panel" role="tabpanel" tabindex="0" data-garage-focus="bike-panel" aria-labelledby="garage-tab-${escape(bike.id)}">
                    <div class="garage-bike-title"><div><h3>${bikeLabel(bike)}</h3><p>${escape(local(bike.role))}</p></div><span class="garage-state ${equipped ? 'is-equipped' : ''}">${escape(stateLabel(profile, bike.id))}</span></div>
                    <div class="garage-bike-art">${image ? `<img src="${escape(image)}" alt="${bikeLabel(bike)}" width="960" height="540" decoding="async">` : `<p>${escape(t().preview)} · ${bikeLabel(bike)}</p>`}</div>
                    <div class="garage-bike-decision"><p>${escape(local(bike.description))}</p>
                        <div class="garage-bike-purchase">${!owned ? `<strong class="garage-price">${number(bike.price)} <small>Cr</small></strong>` : ''}
                            <button type="button" class="garage-primary" data-garage-action="${owned ? 'equip' : 'buy'}" data-garage-focus="bike-action" ${disabled(busy || equipped || (!owned && !quote.ok))}>${equipped ? t().equipped : owned ? t().equip : t().buy}</button>
                            ${!owned && !quote.ok ? `<span class="garage-reason">${escape(missing(bike.price))}</span>` : ''}
                        </div>
                    </div>
                    <section class="garage-performance" aria-labelledby="garage-stats-heading"><h3 id="garage-stats-heading">${t().stats}</h3><dl class="garage-stats">${statRows(getBikeStats(profile, bike.id), getBikeStats(profile, profile.selectedBikeId))}</dl><p class="garage-stat-help">${t().statHelp}</p></section>
                </section>
            </div><section class="garage-tuning" aria-labelledby="garage-tuning-heading"><h3 id="garage-tuning-heading">${t().upgrades}</h3><p class="garage-tuning-help">${t().tuneHelp}</p>${UPGRADE_CATALOG.map(upgrade => upgradeRow(upgrade, profile, bike)).join('')}</section></div>
            <p class="garage-notice ${noticeError ? 'is-negative' : ''}" role="status" aria-live="polite">${escape(busy ? t().working : t()[notice] ?? notice)}</p>
        </div>`;
        root.querySelector('.garage-body').scrollTop = scrollTop;
        if (focusKey && !root.hidden) {
            const target = root.querySelector(`[data-garage-focus="${focusKey}"]`);
            (target && !target.disabled ? target : root.querySelector('#garage-bike-panel'))?.focus({ preventScroll: true });
        }
    }

    async function execute(action, args) {
        busy = true; notice = ''; noticeError = false; render();
        try {
            const result = await actions[action](...args);
            noticeError = result?.ok !== true;
            notice = noticeError ? result?.message ?? 'failed' : 'saved';
            if (!noticeError) onPreview?.(selectedBikeId);
        } catch (error) {
            noticeError = true; notice = 'failed';
            console.error('[Dock-17 garage]', action, error);
        } finally { busy = false; render(); }
    }

    function confirmPurchase(action, args, price, name, invoker) {
        pending = { action, args, invoker };
        const dialog = document.createElement('dialog');
        dialog.className = 'garage-confirm';
        dialog.setAttribute('aria-labelledby', 'garage-confirm-title');
        dialog.setAttribute('aria-describedby', 'garage-confirm-description');
        dialog.innerHTML = `<h3 id="garage-confirm-title">${t().confirm}</h3><p id="garage-confirm-description">${escape(t().spend(number(price), name))}</p><p class="garage-confirm-balance">${escape(t().balanceAfter(number(getProfile().credits - price)))}</p><p>${action === 'purchaseBike' ? t().bikePurchase : t().partPurchase}</p><div class="garage-confirm-actions"><button type="button" data-confirm="cancel" autofocus>${t().cancel}</button><button type="button" class="garage-primary" data-confirm="accept">${action === 'purchaseBike' ? t().buy : t().install}</button></div>`;
        root.append(dialog);
        const dismiss = () => { dialog.close(); dialog.remove(); pending = null; invoker?.focus({ preventScroll: true }); };
        dialog.addEventListener('cancel', event => { event.preventDefault(); dismiss(); });
        dialog.addEventListener('click', event => {
            const choice = event.target.closest('[data-confirm]')?.dataset.confirm;
            if (!choice) return;
            const request = pending;
            dismiss();
            if (choice === 'accept') void execute(request.action, request.args);
        });
        dialog.addEventListener('keydown', event => {
            if (event.key !== 'Tab') return;
            const buttons = [...dialog.querySelectorAll('button:not(:disabled)')];
            const first = buttons[0], last = buttons.at(-1);
            if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus(); }
            else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus(); }
        });
        dialog.showModal();
    }

    function onClick(event) {
        const button = event.target.closest('[data-garage-action]');
        if (!button || button.disabled || pending) return;
        const action = button.dataset.garageAction;
        if (action === 'close') { onPreview?.(null); onClose?.('garage'); return; }
        if (action === 'preview') {
            selectedBikeId = button.dataset.bike; notice = ''; render(); onPreview?.(selectedBikeId); return;
        }
        if (busy) return;
        const profile = getProfile(), bike = bikeById(selectedBikeId);
        if (action === 'equip') { void execute('selectBike', [bike.id]); return; }
        if (action === 'buy') {
            const quote = quoteBike(profile, bike.id);
            if (quote.ok) confirmPurchase('purchaseBike', [bike.id], quote.price, local(bike.name), button);
        } else if (action === 'upgrade') {
            const upgrade = UPGRADE_CATALOG.find(part => part.id === button.dataset.upgrade);
            const quote = quoteUpgrade(profile, bike.id, upgrade.id);
            if (quote.ok) confirmPurchase('purchaseUpgrade', [bike.id, upgrade.id], quote.price, `${local(upgrade.name)} · ${t().level} ${quote.nextLevel}`, button);
        }
    }

    function onKeydown(event) {
        if (pending) return;
        if (event.key === 'Escape') { event.preventDefault(); onPreview?.(null); onClose?.('garage'); return; }
        const tab = event.target.closest('[role="tab"]');
        if (tab && ['ArrowLeft', 'ArrowRight', 'Home', 'End'].includes(event.key)) {
            event.preventDefault();
            const index = BIKE_CATALOG.findIndex(bike => bike.id === selectedBikeId);
            const next = event.key === 'Home' ? 0 : event.key === 'End' ? BIKE_CATALOG.length - 1 : (index + (event.key === 'ArrowRight' ? 1 : -1) + BIKE_CATALOG.length) % BIKE_CATALOG.length;
            selectedBikeId = BIKE_CATALOG[next].id; render();
            root.querySelector(`[data-bike="${selectedBikeId}"]`).focus({ preventScroll: true });
            onPreview?.(selectedBikeId);
        }
        containFocus(event, root);
    }

    function renderCourses() {
        if (!courseRoot) return;
        const focusedTrack = courseRoot.contains(document.activeElement) ? document.activeElement.dataset.track : null;
        const active = typeof options.courseId === 'function' ? options.courseId() : options.courseId ?? 'orbital';
        const courses = options.courses?.length ? options.courses : DEFAULT_COURSES;
        courseRoot.innerHTML = `<div class="garage-shell course-shell"><header class="garage-header"><button type="button" class="garage-back" data-course-close>${t().back}</button><h2 id="course-heading" tabindex="-1">${t().chooseCourse}</h2></header><div class="course-choices">${courses.map(course => {
            const image = assets.courses?.[course.id]?.image ?? course.image;
            return `<button type="button" class="course-choice ${active === course.id ? 'is-selected' : ''}" data-track="${escape(course.id)}" aria-pressed="${active === course.id}">${image ? `<img src="${escape(image)}" alt="" width="960" height="540" decoding="async">` : ''}<span class="course-choice-copy"><strong>${escape(local(course.name ?? course.title ?? course.id))}</strong>${course.description ? `<span>${escape(local(course.description))}</span>` : ''}<span class="course-choice-state">${active === course.id ? t().selected : t().selectCourse}</span></span></button>`;
        }).join('')}</div></div>`;
        if (focusedTrack && !courseRoot.hidden) courseRoot.querySelector(`[data-track="${focusedTrack}"]`)?.focus({ preventScroll: true });
    }
    function onCourseClick(event) {
        if (event.target.closest('[data-course-close]')) { onClose?.('course'); return; }
        const button = event.target.closest('[data-track]');
        if (button) { onCourseSelect?.(button.dataset.track); renderCourses(); }
    }
    function onCourseKeydown(event) {
        if (event.key === 'Escape') { event.preventDefault(); onClose?.('course'); }
        containFocus(event, courseRoot);
    }
    root.addEventListener('click', onClick);
    root.addEventListener('keydown', onKeydown);
    courseRoot?.addEventListener('click', onCourseClick);
    courseRoot?.addEventListener('keydown', onCourseKeydown);
    render(); renderCourses();
    return {
        render, renderCourses,
        open() { selectedBikeId = getProfile().selectedBikeId; render(); root.hidden = false; root.querySelector('.garage-back').focus({ preventScroll: true }); onPreview?.(selectedBikeId); },
        close() { root.hidden = true; onPreview?.(null); },
        setLanguage(value) { language = value; render(); renderCourses(); },
        destroy() { root.removeEventListener('click', onClick); root.removeEventListener('keydown', onKeydown); courseRoot?.removeEventListener('click', onCourseClick); courseRoot?.removeEventListener('keydown', onCourseKeydown); },
    };
}

function containFocus(event, root) {
    if (event.key !== 'Tab') return;
    const items = [...root.querySelectorAll('button:not(:disabled), [tabindex="0"]')].filter(item => !item.closest('[hidden]'));
    const first = items[0], last = items.at(-1);
    if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last?.focus(); }
    else if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first?.focus(); }
}
