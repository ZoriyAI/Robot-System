/** Original Dock-17 garage policy. Pure functions; the host commits each returned
 * profile in ONE serialized read/modify/write transaction (IndexedDB or Web Locks).
 * This is local single-player integrity, not a server-authoritative anti-cheat.
 * Numbers are authored here, not copied from a commercial game's economy.
 */
import { COURSE_CATALOG, createCourse } from './space-course.mjs';

export const PROFILE_SCOPE = 'dock17.garage';
export const PROFILE_VERSION = 1;
// Stable across releases and course changes. Never add the app/build version.
export const GARAGE_STORAGE_KEY = 'dock17.garage.profile';
const deepFreeze = value => {
    if (value && typeof value === 'object') {
        for (const child of Object.values(value)) deepFreeze(child);
        Object.freeze(value);
    }
    return value;
};
export const ECONOMY = deepFreeze({
    startingCredits: 0, finishBase: 320, perLap: 20, raceParticipation: 40,
    placement: [80, 40, 20], maxPaidLaps: 3, maxLaps: 20,
    maxCredits: Number.MAX_SAFE_INTEGER, maxRewardIds: 64, maxPendingRuns: 16,
    staleRunMs: 86_400_000, maxProfileChars: 65_536,
});
export const BIKE_CATALOG = deepFreeze([
    { id:'iskra', name:'Iskra', price:0, role:{en:'Balanced starter',ru:'Универсальный старт'},
        description:{en:'A steady all-rounder for learning every course.',ru:'Устойчивый универсал для знакомства с каждой трассой.'},
        baseStats:{topSpeed:1,thrust:1,grip:1,braking:1,boost:1,cooling:1} },
    { id:'vector', name:'Vector', price:1200, role:{en:'Nimble cornering',ru:'Манёвренность в поворотах'},
        description:{en:'Quicker direction changes and braking; less speed on long straights.',ru:'Быстрые смены направления и торможение; ниже скорость на длинных прямых.'},
        baseStats:{topSpeed:.97,thrust:1.03,grip:1.14,braking:1.10,boost:.97,cooling:1.04} },
    { id:'manta', name:'Manta', price:1800, role:{en:'Straight-line speed',ru:'Скорость на прямых'},
        description:{en:'More speed and boost; wider braking margins in tight bends.',ru:'Выше скорость и мощнее ускоритель; тормозить перед тесными поворотами нужно раньше.'},
        baseStats:{topSpeed:1.10,thrust:1.04,grip:.95,braking:.97,boost:1.08,cooling:.96} },
]);
export const UPGRADE_CATALOG = deepFreeze([
    {id:'thrust',name:{en:'Drive coils',ru:'Тяговые катушки'},
        description:{en:'More acceleration from every corner.',ru:'Более быстрый разгон после каждого поворота.'},
        tradeoff:{en:'Slightly slower heat recovery.',ru:'Немного медленнее отводится тепло.'},
        prices:[300,500,750],maxLevel:3,effects:{thrust:.07,cooling:-.012}},
    {id:'grip',name:{en:'Vector vanes',ru:'Направляющие лопатки'},
        description:{en:'Stronger steering authority at speed.',ru:'Более уверенное управление на скорости.'},
        tradeoff:{en:'A small top-speed cost.',ru:'Небольшое снижение максимальной скорости.'},
        prices:[300,500,750],maxLevel:3,effects:{grip:.065,topSpeed:-.008}},
    {id:'braking',name:{en:'Brake field',ru:'Тормозное поле'},
        description:{en:'More braking force and shorter stopping distance.',ru:'Выше тормозное усилие и короче тормозной путь.'},
        tradeoff:{en:'A small acceleration cost.',ru:'Небольшое снижение разгона.'},
        prices:[300,500,750],maxLevel:3,effects:{braking:.08,thrust:-.008}},
    {id:'boost',name:{en:'Pulse chamber',ru:'Импульсная камера'},
        description:{en:'More power while boost is active.',ru:'Больше мощности при включённом ускорителе.'},
        tradeoff:{en:'Heat takes slightly longer to clear.',ru:'Тепло отводится немного дольше.'},
        prices:[300,500,750],maxLevel:3,effects:{boost:.075,cooling:-.018}},
    {id:'cooling',name:{en:'Thermal fins',ru:'Теплоотводящие рёбра'},
        description:{en:'Faster heat recovery between boost bursts.',ru:'Более быстрое охлаждение между импульсами ускорения.'},
        tradeoff:{en:'A small top-speed cost.',ru:'Небольшое снижение максимальной скорости.'},
        prices:[300,500,750],maxLevel:3,effects:{cooling:.10,topSpeed:-.006}},
]);
const bikeFor = id => BIKE_CATALOG.find(bike => bike.id === id);
const upgradeFor = id => UPGRADE_CATALOG.find(upgrade => upgrade.id === id);
const courses = new Map(COURSE_CATALOG.map(entry => [entry.id, createCourse(entry.id)]));
const isObject = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const isCount = value => Number.isSafeInteger(value) && value >= 0;
const isRunId = value => typeof value === 'string' && /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(value);
const normalizeId = value => value.toLowerCase();
const levelsAtZero = () => Object.fromEntries(UPGRADE_CATALOG.map(part => [part.id,0]));
export function createProfile() {
    return {scope:PROFILE_SCOPE,version:PROFILE_VERSION,credits:ECONOMY.startingCredits,
        selectedBikeId:'iskra',bikes:Object.fromEntries(BIKE_CATALOG.map(bike =>
            [bike.id,{owned:bike.id==='iskra',levels:levelsAtZero()}])),
        rewardIds:[],pendingRuns:[],totalFinishes:0,revision:0};
}
function validRun(run, profile) {
    if (!isObject(run) || !isRunId(run.runId) || !['race','trial'].includes(run.mode)) return false;
    const course = courses.get(run.trackId);
    return !!course && typeof run.courseVersion === 'string' && run.courseVersion.length > 0 && run.courseVersion.length <= 80 &&
        Number.isInteger(run.laps) && run.laps >= 1 && run.laps <= ECONOMY.maxLaps &&
        Number.isInteger(run.participants) && (run.mode === 'trial' ? run.participants === 1 : run.participants >= 2 && run.participants <= 8) &&
        ['rookie','standard','expert'].includes(run.difficulty) && isCount(run.createdAt) &&
        !!bikeFor(run.bikeId) && profile.bikes[run.bikeId].owned === true;
}
/** Unknown/future/corrupt data stays read-only. The host must preserve the raw
 * value rather than write this diagnostic projection over a real saved wallet.
 * New releases reuse version1 until an explicit migration is implemented here.
 */
export function decodeProfile(raw) {
    const profile = createProfile();
    if (raw === null || raw === undefined) return {profile,status:'new',issues:[],writable:true};
    let value = raw;
    if (typeof raw === 'string') {
        if (raw.length > ECONOMY.maxProfileChars) return {profile,status:'invalid',issues:['profile-too-large'],writable:false};
        try { value = JSON.parse(raw); }
        catch { return {profile,status:'invalid',issues:['invalid-json'],writable:false}; }
    }
    if (!isObject(value) || value.scope !== PROFILE_SCOPE) return {profile,status:'invalid',issues:['wrong-scope'],writable:false};
    // Preserve the recognized safe wallet in a diagnostic projection even when
    // a newer profile cannot be edited by an older application build.
    if (isCount(value.credits)) profile.credits = value.credits;
    if (value.version !== PROFILE_VERSION) return {profile,status:'unsupported-version',issues:['unsupported-version'],writable:false};
    const issues = [];
    for (const field of ['credits','revision','totalFinishes']) {
        if (!isCount(value[field])) issues.push(`invalid-${field}`);
        else profile[field] = value[field];
    }
    if (!isObject(value.bikes)) issues.push('invalid-bikes');
    else for (const bike of BIKE_CATALOG) {
        const saved = value.bikes[bike.id];
        if (!isObject(saved) || typeof saved.owned !== 'boolean' || !isObject(saved.levels)) {
            issues.push(`invalid-bike-${bike.id}`); continue;
        }
        profile.bikes[bike.id].owned = bike.id === 'iskra' || saved.owned;
        if (bike.id === 'iskra' && !saved.owned) issues.push('starter-not-owned');
        for (const part of UPGRADE_CATALOG) {
            const level = saved.levels[part.id];
            if (!Number.isInteger(level) || level < 0 || level > part.maxLevel || (!saved.owned && level !== 0)) issues.push(`invalid-level-${bike.id}-${part.id}`);
            else profile.bikes[bike.id].levels[part.id] = level;
        }
    }
    if (!bikeFor(value.selectedBikeId) || !profile.bikes[value.selectedBikeId].owned) issues.push('invalid-selection');
    else profile.selectedBikeId = value.selectedBikeId;
    if (!Array.isArray(value.rewardIds) || value.rewardIds.length > ECONOMY.maxRewardIds || value.rewardIds.some(id => !isRunId(id))) issues.push('invalid-reward-ids');
    else {
        profile.rewardIds = value.rewardIds.map(normalizeId);
        if (new Set(profile.rewardIds).size !== profile.rewardIds.length) issues.push('duplicate-reward-ids');
    }
    if (!Array.isArray(value.pendingRuns) || value.pendingRuns.length > ECONOMY.maxPendingRuns) issues.push('invalid-pending-runs');
    else {
        for (const run of value.pendingRuns) {
            if (!validRun(run,profile)) { issues.push('invalid-pending-run'); continue; }
            const copy = {runId:normalizeId(run.runId),mode:run.mode,trackId:run.trackId,courseVersion:run.courseVersion,
                bikeId:run.bikeId,laps:run.laps,participants:run.participants,difficulty:run.difficulty,createdAt:run.createdAt};
            if (profile.rewardIds.includes(copy.runId) || profile.pendingRuns.some(other => other.runId === copy.runId)) issues.push('duplicate-pending-run');
            else profile.pendingRuns.push(copy);
        }
    }
    return {profile,status:issues.length?'invalid':'ready',issues,writable:issues.length===0};
}
function checked(profile) {
    const decoded = decodeProfile(profile);
    return decoded.writable ? decoded.profile : null;
}
function failure(profile,reason,extra={}) {
    // Never return the caller's mutable object, even on a rejected action.
    return {profile:decodeProfile(profile).profile,ok:false,reason,spent:0,...extra};
}
function success(profile,extra={}) {
    if (profile.revision === Number.MAX_SAFE_INTEGER) return failure(profile,'revision-limit');
    profile.revision++;
    return {profile,ok:true,reason:'ok',spent:0,...extra};
}
export function getBikeStats(profile,bikeId=profile?.selectedBikeId ?? 'iskra') {
    const safe = checked(profile);
    const bike = bikeFor(bikeId);
    if (!safe || !bike) return null;
    const stats = {...bike.baseStats};
    for (const part of UPGRADE_CATALOG) for (const [stat,delta] of Object.entries(part.effects)) {
        stats[stat] += delta * safe.bikes[bikeId].levels[part.id];
    }
    return Object.fromEntries(Object.entries(stats).map(([key,value]) => [key,Math.round(value*1e6)/1e6]));
}
export const deriveBikeStats = getBikeStats;
export function quoteBike(profile,bikeId) {
    const safe = checked(profile), bike = bikeFor(bikeId);
    const reason = !safe?'invalid-profile':!bike?'unknown-bike':safe.bikes[bikeId].owned?'already-owned':safe.credits<bike.price?'insufficient-credits':'ok';
    return {ok:reason==='ok',reason,price:bike?.price ?? null};
}
export function purchaseBike(profile,bikeId) {
    const quote = quoteBike(profile,bikeId);
    if (!quote.ok) return failure(profile,quote.reason);
    const next = checked(profile);
    if (next.revision === Number.MAX_SAFE_INTEGER) return failure(profile,'revision-limit');
    next.credits -= quote.price;
    next.bikes[bikeId].owned = true;
    return success(next,{spent:quote.price});
}
export function selectBike(profile,bikeId) {
    const next = checked(profile);
    if (!next) return failure(profile,'invalid-profile');
    if (!bikeFor(bikeId)) return failure(profile,'unknown-bike');
    if (!next.bikes[bikeId].owned) return failure(profile,'bike-not-owned');
    if (next.selectedBikeId === bikeId) return {profile:next,ok:true,reason:'already-selected',spent:0};
    if (next.revision === Number.MAX_SAFE_INTEGER) return failure(profile,'revision-limit');
    next.selectedBikeId = bikeId;
    return success(next);
}
export function quoteUpgrade(profile,bikeId,category) {
    const safe = checked(profile), bike = bikeFor(bikeId), part = upgradeFor(category);
    const level = safe && bike && part ? safe.bikes[bikeId].levels[category] : null;
    const price = part && level !== null && level < part.maxLevel ? part.prices[level] : null;
    const reason = !safe?'invalid-profile':!bike?'unknown-bike':!part?'unknown-upgrade':!safe.bikes[bikeId].owned?'bike-not-owned':level>=part.maxLevel?'max-level':safe.credits<price?'insufficient-credits':'ok';
    return {ok:reason==='ok',reason,price,level,nextLevel:level===null?null:Math.min(part.maxLevel,level+1),maxLevel:part?.maxLevel ?? null};
}
export function purchaseUpgrade(profile,bikeId,category) {
    const quote = quoteUpgrade(profile,bikeId,category);
    if (!quote.ok) return failure(profile,quote.reason);
    const next = checked(profile);
    if (next.revision === Number.MAX_SAFE_INTEGER) return failure(profile,'revision-limit');
    next.credits -= quote.price;
    next.bikes[bikeId].levels[category]++;
    return success(next,{spent:quote.price,level:quote.nextLevel});
}
/** The caller supplies a fresh crypto.randomUUID() and commits registration
 * before countdown. No reward can be claimed solely by inventing a receipt.
 * Pending tickets are bounded, so crashed tabs never block future starts.
 */
export function registerRun(profile,request) {
    const next = checked(profile);
    if (!next) return failure(profile,'invalid-profile');
    if (!isObject(request) || !isRunId(request.runId)) return failure(profile,'invalid-run-id');
    const runId = normalizeId(request.runId);
    if (next.rewardIds.includes(runId)) return failure(profile,'already-awarded');
    if (next.pendingRuns.some(run => run.runId === runId)) return failure(profile,'already-registered');
    if (next.revision === Number.MAX_SAFE_INTEGER) return failure(profile,'revision-limit');
    const course = courses.get(request.trackId);
    const run = {runId,mode:request.mode,trackId:request.trackId,courseVersion:course?.COURSE_VERSION,
        bikeId:request.bikeId ?? next.selectedBikeId,laps:request.laps,
        participants:request.participants ?? (request.mode==='trial'?1:4),
        difficulty:request.difficulty ?? 'standard',createdAt:request.createdAt ?? 0};
    if (!validRun(run,next)) return failure(profile,'invalid-run');
    const expiredRunIds = next.pendingRuns.filter(pending => run.createdAt >= pending.createdAt && run.createdAt-pending.createdAt > ECONOMY.staleRunMs).map(pending => pending.runId);
    next.pendingRuns = next.pendingRuns.filter(pending => !expiredRunIds.includes(pending.runId));
    let displacedRunId = null;
    if (next.pendingRuns.length >= ECONOMY.maxPendingRuns) displacedRunId = next.pendingRuns.shift().runId;
    next.pendingRuns.push(run);
    return success(next,{run:{...run},expiredRunIds,displacedRunId});
}
export function abandonRun(profile,runId) {
    const next = checked(profile);
    if (!next) return failure(profile,'invalid-profile');
    if (!isRunId(runId)) return failure(profile,'invalid-run-id');
    const id = normalizeId(runId), pending = next.pendingRuns.some(run => run.runId===id);
    if (!pending) return {profile:next,ok:true,reason:'already-closed',spent:0};
    if (next.revision === Number.MAX_SAFE_INTEGER) return failure(profile,'revision-limit');
    next.pendingRuns = next.pendingRuns.filter(run => run.runId!==id);
    return success(next);
}
export function validateFinishReceipt(profile,receipt) {
    const safe = checked(profile);
    if (!safe) return {ok:false,reason:'invalid-profile'};
    if (!isObject(receipt) || !isRunId(receipt.runId)) return {ok:false,reason:'invalid-run-id'};
    const runId = normalizeId(receipt.runId);
    if (safe.rewardIds.includes(runId)) return {ok:false,reason:'already-awarded'};
    const run = safe.pendingRuns.find(pending => pending.runId===runId);
    if (!run) return {ok:false,reason:'run-not-registered'};
    if (receipt.finished !== true) return {ok:false,reason:'unfinished'};
    if (receipt.mode!==run.mode || receipt.trackId!==run.trackId || receipt.laps!==run.laps || receipt.participants!==run.participants ||
        (receipt.courseVersion!==undefined && receipt.courseVersion!==run.courseVersion) ||
        (receipt.bikeId!==undefined && receipt.bikeId!==run.bikeId)) return {ok:false,reason:'run-mismatch'};
    const course = courses.get(run.trackId), target = course.TRACK_LENGTH*run.laps;
    if (run.courseVersion !== course.COURSE_VERSION) return {ok:false,reason:'obsolete-course'};
    if (!Number.isFinite(receipt.distance) || Math.abs(receipt.distance-target)>.01 ||
        !Number.isInteger(receipt.gates) || receipt.gates!==course.SECTOR_GATES.length*run.laps) return {ok:false,reason:'incomplete-course'};
    if (!Number.isFinite(receipt.finishTime) || receipt.finishTime<=0 || !Number.isFinite(receipt.rawFinishTime) ||
        receipt.rawFinishTime<receipt.finishTime || receipt.rawFinishTime<target/180) return {ok:false,reason:'invalid-time'};
    if (!Number.isInteger(receipt.position) || receipt.position<1 || receipt.position>run.participants ||
        (run.mode==='trial' && receipt.position!==1)) return {ok:false,reason:'invalid-position'};
    return {ok:true,reason:'ok',run:{...run}};
}
export function awardFinish(profile,receipt) {
    const validation = validateFinishReceipt(profile,receipt);
    if (!validation.ok) return failure(profile,validation.reason,{reward:0,breakdown:null});
    const next = checked(profile), run = validation.run;
    const breakdown = {finish:ECONOMY.finishBase,laps:ECONOMY.perLap*Math.min(run.laps,ECONOMY.maxPaidLaps),
        race:run.mode==='race'?ECONOMY.raceParticipation:0,
        placement:run.mode==='race'?(ECONOMY.placement[receipt.position-1] ?? 0):0};
    const reward = Object.values(breakdown).reduce((sum,value) => sum+value,0);
    if (next.credits>ECONOMY.maxCredits-reward || next.totalFinishes===Number.MAX_SAFE_INTEGER || next.revision===Number.MAX_SAFE_INTEGER) return failure(profile,'wallet-limit',{reward:0,breakdown:null});
    next.credits += reward;
    next.totalFinishes++;
    next.pendingRuns = next.pendingRuns.filter(pending => pending.runId!==run.runId);
    next.rewardIds = [...next.rewardIds,run.runId].slice(-ECONOMY.maxRewardIds);
    return success(next,{reward,breakdown,runId:run.runId});
}
