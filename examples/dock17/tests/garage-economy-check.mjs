import assert from 'node:assert/strict';
import { BIKE_CATALOG, UPGRADE_CATALOG, ECONOMY, GARAGE_STORAGE_KEY, PROFILE_SCOPE,
    createProfile,decodeProfile,getBikeStats,quoteBike,quoteUpgrade,purchaseBike,
    selectBike,purchaseUpgrade,registerRun,abandonRun,validateFinishReceipt,awardFinish } from '../src/garage-economy.mjs';
import { COURSE_CATALOG, createCourse } from '../src/space-course.mjs';

let assertions = 0;
const check = (actual,expected,message) => { assertions++; assert.deepEqual(actual,expected,message ?? ""); };
const uuid = n => `00000000-0000-4000-8000-${n.toString(16).padStart(12,'0')}`;
function freeze(value) { if(value&&typeof value==='object') { Object.values(value).forEach(freeze); Object.freeze(value); } return value; }
function request(n,overrides={}) { return {runId:uuid(n),mode:'race',trackId:'orbital',laps:2,participants:4,createdAt:n*1000,...overrides}; }
function receiptFor(run,overrides={}) {
    const course=createCourse(run.trackId);
    return {runId:run.runId,mode:run.mode,trackId:run.trackId,finished:true,
        finishTime:100,rawFinishTime:103,distance:course.TRACK_LENGTH*run.laps,
        gates:course.SECTOR_GATES.length*run.laps,laps:run.laps,
        position:run.participants,participants:run.participants,...overrides};
}
function finish(profile,n,overrides={},result={}) {
    const registered=registerRun(profile,request(n,overrides));
    assert.equal(registered.ok,true);
    const receipt=receiptFor(registered.run,result);
    const awarded=awardFinish(registered.profile,receipt);
    assert.equal(awarded.ok,true);
    return {...awarded,receipt};
}
const fresh=freeze(createProfile());
check(decodeProfile(null).status,'new');
check(decodeProfile(JSON.stringify(fresh)).profile,fresh);
check(GARAGE_STORAGE_KEY,'dock17.garage.profile');
check(BIKE_CATALOG.map(b=>b.id),['iskra','vector','manta']);
check(UPGRADE_CATALOG.map(p=>p.id),['thrust','grip','braking','boost','cooling']);
check(getBikeStats(fresh),{topSpeed:1,thrust:1,grip:1,braking:1,boost:1,cooling:1});
check(selectBike(fresh,'vector').reason,'bike-not-owned');
check(purchaseBike(fresh,'vector').reason,'insufficient-credits');
check(purchaseBike(fresh,'iskra').reason,'already-owned');
for (const bad of ['', 'toString', '__proto__', 'constructor', null, undefined, 2, {}]) {
    check(purchaseBike(fresh,bad).ok,false);
    check(selectBike(fresh,bad).ok,false);
    check(purchaseUpgrade(fresh,'iskra',bad).ok,false);
    if (bad !== undefined) check(getBikeStats(fresh,bad),null);
}
const first=finish(fresh,1);
check(first.reward,400,'a last-place finisher earns the complete finish award');
check(first.breakdown,{finish:320,laps:40,race:40,placement:0});
check(first.profile.credits,400);
check(first.profile.totalFinishes,1);
check(first.profile.pendingRuns,[]);
check(first.profile.rewardIds,[uuid(1)]);
check(fresh.credits,0,'input profile never changes');
const firstPart=purchaseUpgrade(freeze(first.profile),'iskra','thrust');
check(firstPart.ok,true,'the first losing race funds a meaningful part');
check(firstPart.spent,300);
check(firstPart.profile.credits,100);
check(getBikeStats(firstPart.profile).thrust,1.07);
check(getBikeStats(firstPart.profile).cooling,.988);
check(first.profile.bikes.iskra.levels.thrust,0);
check(decodeProfile(JSON.stringify(firstPart.profile)).profile,firstPart.profile,'wallet and permanent parts survive app reload');
check(awardFinish(first.profile,first.receipt).reason,'already-awarded');
check(registerRun(first.profile,request(1)).reason,'already-awarded');
check(awardFinish(decodeProfile(JSON.stringify(first.profile)).profile,first.receipt).reward,0);
let afterUpgrade=firstPart.profile;
let racesToVector=0;
while (!quoteBike(afterUpgrade,'vector').ok) afterUpgrade=finish(afterUpgrade,10+(racesToVector++)).profile;
check(racesToVector,3);
const vector=purchaseBike(afterUpgrade,'vector');
check(vector.ok,true);
check(vector.profile.selectedBikeId,'iskra','purchase does not unexpectedly equip a bike');
const selected=selectBike(vector.profile,'vector');
check(selected.profile.selectedBikeId,'vector');
check(getBikeStats(selected.profile).grip,1.14);
check(getBikeStats(selected.profile).topSpeed,.97);
check(getBikeStats(selected.profile).thrust,1.03,'Iskra parts never leak onto Vector');
check(selected.profile.bikes.iskra.levels.thrust,1);
check(selectBike(selected.profile,'vector').reason,'already-selected');
let rich={...selected.profile,credits:100_000};
for (const bike of BIKE_CATALOG) {
    if(!rich.bikes[bike.id].owned) rich=purchaseBike(rich,bike.id).profile;
    for (const category of UPGRADE_CATALOG) {
        const before=getBikeStats(rich,bike.id);
        for (let level=rich.bikes[bike.id].levels[category.id];level<category.maxLevel;level++) {
            const quoted=quoteUpgrade(rich,bike.id,category.id);
            check(quoted.price,category.prices[level]);
            const bought=purchaseUpgrade(rich,bike.id,category.id);
            check(bought.ok,true);rich=bought.profile;
        }
        check(purchaseUpgrade(rich,bike.id,category.id).reason,'max-level');
        check(getBikeStats(rich,bike.id)[category.id]>before[category.id],true);
    }
    check(Object.values(getBikeStats(rich,bike.id)).every(x=>Number.isFinite(x)&&x>.8&&x<1.6),true);
}
check(getBikeStats(rich,'manta').topSpeed>getBikeStats(rich,'iskra').topSpeed,true);
check(getBikeStats(rich,'vector').grip>getBikeStats(rich,'iskra').grip,true);
check(quoteUpgrade(fresh,'vector','grip').reason,'bike-not-owned');
check(quoteUpgrade(fresh,'nope','grip').reason,'unknown-bike');
check(quoteUpgrade(fresh,'iskra','nope').reason,'unknown-upgrade');

for (const course of COURSE_CATALOG) for(const mode of ['race','trial']) {
    const won=finish(fresh,100+assertions,{trackId:course.id,mode,participants:mode==='trial'?1:8,laps:1},{position:1});
    check(won.reward,mode==='trial'?340:460);
    check(won.profile.credits>=UPGRADE_CATALOG[0].prices[0],true);
}
const pending=registerRun(fresh,request(500));
check(pending.ok,true);
check(registerRun(pending.profile,request(500)).reason,'already-registered');
const validReceipt=receiptFor(pending.run);
check(validateFinishReceipt(pending.profile,validReceipt).ok,true);
for (const invalid of [
    {finished:false},{finished:1},{mode:'practice'},{mode:'trial'},{trackId:'relay'},
    {courseVersion:'some-old-course'},{bikeId:'manta'}, {laps:3},{participants:8},
    {finishTime:NaN},{finishTime:Infinity},{finishTime:0},{finishTime:-1},
    {rawFinishTime:Infinity},{rawFinishTime:2},{rawFinishTime:99},
    {distance:1},{distance:NaN},{distance:Infinity},{distance:validReceipt.distance+1},
    {gates:0},{gates:NaN},{gates:6.1},{position:0},{position:1.5},{position:9},
    {runId:uuid(501)},{runId:'run'},{runId:42},
]) {
    const rejected=awardFinish(freeze(pending.profile),{...validReceipt,...invalid});
    check(rejected.ok,false,JSON.stringify(invalid));check(rejected.reward,0);
    check(rejected.profile,pending.profile,'invalid claims retain the pending valid run and wallet');
}
for (const invalid of [
    {mode:'practice'},{trackId:'unknown'},{trackId:'__proto__'},{bikeId:'manta'},
    {laps:0},{laps:21},{laps:2.5},{laps:Infinity},{participants:0},{participants:9},
    {difficulty:'anything'},{createdAt:-1},{createdAt:NaN},{runId:'not-a-uuid'},
    {runId:'00000000-0000-1000-8000-000000000001'},
    {mode:'trial',participants:2},
]) check(registerRun(fresh,request(600,invalid)).ok,false,JSON.stringify(invalid));
const abandoned=abandonRun(pending.profile,uuid(500));
check(abandoned.ok,true);check(abandoned.profile.pendingRuns,[]);
check(awardFinish(abandoned.profile,validReceipt).reason,'run-not-registered');
check(abandonRun(abandoned.profile,uuid(500)).reason,'already-closed');
check(abandonRun(fresh,'wrong').ok,false);
let manyPending=fresh;
for(let i=0;i<30;i++) manyPending=registerRun(manyPending,request(700+i)).profile;
check(manyPending.pendingRuns.length,ECONOMY.maxPendingRuns);
check(manyPending.pendingRuns[0].runId,uuid(714));
const noCrashBlock=registerRun(manyPending,request(900,{createdAt:ECONOMY.staleRunMs+1_000_000}));
check(noCrashBlock.ok,true);check(noCrashBlock.profile.pendingRuns.length,1);
check(noCrashBlock.expiredRunIds.length,16);
// Forgetting explanatory history never makes an old completed run payable.
let manyAwards=first.profile;
for(let n=1000;n<1080;n++) manyAwards=finish(manyAwards,n).profile;
check(manyAwards.rewardIds.length,ECONOMY.maxRewardIds);
check(manyAwards.rewardIds.includes(uuid(1)),false);
check(awardFinish(manyAwards,first.receipt).reason,'run-not-registered');
const capitals=registerRun(fresh,request(0xabcdef));
const capitalReceipt=receiptFor(capitals.run,{runId:capitals.run.runId.toUpperCase()});
check(awardFinish(capitals.profile,capitalReceipt).ok,true,'UUID case does not change receipt identity');
const oldCourse=JSON.parse(JSON.stringify(pending.profile));
oldCourse.pendingRuns[0].courseVersion='dock17-orbital-old';
check(decodeProfile(oldCourse).writable,true,'an interrupted old-course run must not lock the wallet after an app upgrade');
check(awardFinish(oldCourse,validReceipt).reason,'obsolete-course');
check(abandonRun(oldCourse,uuid(500)).ok,true);
const malformeds = ['{','', '[]','null','42','"hello"',' '.repeat(ECONOMY.maxProfileChars+1),
    {...firstPart.profile,scope:'other'}, {...firstPart.profile,credits:-1},
    {...firstPart.profile,credits:Infinity}, {...firstPart.profile,credits:'400'},
    {...firstPart.profile,revision:NaN}, {...firstPart.profile,totalFinishes:-1},
    {...firstPart.profile,selectedBikeId:'manta'}, {...firstPart.profile,bikes:null},
    {...firstPart.profile,rewardIds:[uuid(1),uuid(1)]},
    {...firstPart.profile,rewardIds:['a'.repeat(10000)]},
    {...firstPart.profile,pendingRuns:[{}]},
    {...firstPart.profile,pendingRuns:Array(17).fill(pending.run)},
    {...firstPart.profile,rewardIds:Array(65).fill(uuid(1))}];
for(const bad of malformeds) {
    const decoded=decodeProfile(bad);check(decoded.writable,false);
    check(purchaseBike(typeof bad==='object'?bad:{},'vector').ok,false);
}
const future=decodeProfile({...firstPart.profile,version:99});
check(future.status,'unsupported-version');check(future.writable,false);check(future.profile.credits,100);
const fullWallet={...pending.profile,credits:Number.MAX_SAFE_INTEGER};
const overflow=awardFinish(fullWallet,validReceipt);
check(overflow.ok,false);check(overflow.reason,'wallet-limit');check(overflow.profile,fullWallet);
const fullRevision={...pending.profile,revision:Number.MAX_SAFE_INTEGER};
check(awardFinish(fullRevision,validReceipt).ok,false);
check(abandonRun(fullRevision,uuid(500)).profile,fullRevision);
check(registerRun(fullRevision,request(10000)).profile,fullRevision);
const fullSelection={...rich,revision:Number.MAX_SAFE_INTEGER};
check(selectBike(fullSelection,'manta').profile,fullSelection);
check(purchaseUpgrade({...fresh,credits:1000,revision:Number.MAX_SAFE_INTEGER},'iskra','thrust').ok,false);
console.log(JSON.stringify({status:'PASS',assertions,scope:'pure garage domain; browser transaction and rendering owned by host',
    firstLosingFinishCredits:first.reward,firstUpgradeCost:firstPart.spent,racesAfterFirstUpgradeToVector:racesToVector,
    savingFinishesToManta:Math.ceil(1800/400),recentRewardLimit:manyAwards.rewardIds.length,pendingLimit:manyPending.pendingRuns.length,
    baselineStats:getBikeStats(fresh),vectorStats:getBikeStats(selected.profile),allCategories:UPGRADE_CATALOG.map(p=>p.id)}));
