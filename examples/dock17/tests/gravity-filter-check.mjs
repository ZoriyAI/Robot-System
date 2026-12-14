import assert from "node:assert/strict";
import { createGravityFilter } from "../src/gravity-filter.mjs";

const STILL = { x:0, y:0, z:9.8 };
const BETA_RATE = { alpha:0, beta:90, gamma:0 };
const GAMMA_RATE = { alpha:0, beta:0, gamma:90 };
const YAW_RATE = { alpha:90, beta:0, gamma:0 };
const sideways = { x:-4.9, y:0, z:Math.sqrt(9.8**2 - 4.9**2) };

for (const value of [null, {x:null,y:0,z:9.8}, {x:0,y:0,z:0},
    {x:0,y:Infinity,z:9.8}, {x:0,y:0,z:22}]) {
    assert.equal(createGravityFilter().read(value,YAW_RATE,0),null);
}
const fresh = createGravityFilter();
assert.equal(fresh.read(STILL,YAW_RATE,0).z,-1);
for (let time=10; time<=1000; time+=10) {
    const estimate=fresh.read(STILL,YAW_RATE,time);
    assert.equal(estimate.z,-1,"Yaw around the gravity axis does not change down.");
}

function initialMovement(rate) {
    const filter = createGravityFilter();
    filter.read(STILL,null,0);
    return filter.read(STILL,rate,20);
}
assert.ok(initialMovement(BETA_RATE).y < -.02,"Positive beta (X) predicts gravity towards negative Y.");
assert.ok(initialMovement(GAMMA_RATE).x > .02,"Positive gamma (Y) predicts gravity towards positive X.");
assert.equal(initialMovement(YAW_RATE).z,-1);
assert.equal(initialMovement({alpha:null,beta:90,gamma:0}).z,-1);
assert.equal(initialMovement({alpha:0,beta:3000,gamma:0}).z,-1);

function responseAt(interval) {
    const filter=createGravityFilter();
    filter.read(STILL,null,0);
    let estimate;
    for(let time=interval; time<=300; time+=interval) estimate=filter.read(sideways,null,time);
    return estimate.x;
}
assert.ok(responseAt(10) > .44 && responseAt(10) < .51,"Fallback converges without a gyro.");
assert.ok(Math.abs(responseAt(10)-responseAt(25)) < .006,"The time constants remain comparable across event rates.");

const recovered=createGravityFilter();
recovered.read(STILL,null,0);
assert.equal(recovered.read({x:0,y:0,z:0},BETA_RATE,30),null);
const afterGap=recovered.read(sideways,BETA_RATE,350);
assert.equal(afterGap.x,.5,"A long gap starts from the new gravity reading with no gyro jump.");
assert.ok(Math.abs(Math.hypot(afterGap.x,afterGap.y,afterGap.z)-1)<1e-10);
recovered.reset();
assert.equal(recovered.read(STILL,BETA_RATE,351).z,-1);
assert.equal(recovered.read(sideways,BETA_RATE,351).z,-1,"Duplicate timestamps cannot apply a second rotation.");

console.log(JSON.stringify({status:"PASS",scope:"synthetic gravity and angular velocity",
    axes:"beta/X gamma/Y alpha/Z", ratesHz:[100,40], invalid:5, longGapMs:350}));
