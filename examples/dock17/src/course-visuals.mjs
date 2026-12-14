import * as THREE from "three";
import { sampleTrack } from "./simulation.mjs";
import { SPACE_RINGS, COURSE_GAPS, COURSE_LOOP, COURSE_LOOPS, COURSE_VERSION } from "./space-course.mjs";
import ringFile from "../art/space-course/jump-ring-meshopt.glb";

const Y = new THREE.Vector3(0, 1, 0), Z = new THREE.Vector3(0, 0, 1);
const direction = new THREE.Vector3(), vertical = new THREE.Vector3(), right = new THREE.Vector3();
const basis = new THREE.Matrix4(), local = new THREE.Quaternion();

/** Lane-positive normal is deliberately opposite the bike's local +X. */
export function trackPoint(point, across = 0, rise = 0, target = new THREE.Vector3()) {
    return target.set(point.x + point.nx * across + point.ux * rise,
        point.y + point.ny * across + point.uy * rise,
        point.z + point.nz * across + point.uz * rise);
}

/** A proper orthonormal rotation remains continuous through the inverted loop. */
export function trackQuaternion(point, heading = 0, roll = 0, target = new THREE.Quaternion()) {
    direction.set(point.tx, point.ty, point.tz).normalize();
    vertical.set(point.ux, point.uy, point.uz).normalize();
    right.crossVectors(vertical, direction).normalize();
    vertical.crossVectors(direction, right).normalize();
    target.setFromRotationMatrix(basis.makeBasis(right, vertical, direction));
    if (heading) target.multiply(local.setFromAxisAngle(Y, -heading));
    if (roll) target.multiply(local.setFromAxisAngle(Z, roll));
    return target;
}

export async function createCourseVisuals(loader, scene) {
    const group = new THREE.Group();
    group.name = "Original space-bike course: jump gates and landing cues";
    const asset = await loader.loadAsync(ringFile);
    const gates = SPACE_RINGS.map(definition => {
        const p = sampleTrack(definition.s), node = new THREE.Group();
        node.name = definition.id;
        node.position.copy(trackPoint(p, definition.d, definition.height));
        node.quaternion.copy(trackQuaternion(p));
        const model = asset.scene.clone(true), emission = [];
        model.traverse(part => {
            if (!part.isMesh) return;
            part.castShadow = !part.material.emissive?.getHex();
            part.receiveShadow = true;
            part.material = part.material.clone();
            if (/emission/i.test(part.material.name)) emission.push(part.material);
        });
        node.add(model); group.add(node);
        return { definition, node, emission, pulse: 0 };
    });
    const cues = new THREE.Group();
    cues.name = "Launch and landing thresholds";
    const cueMaterial = new THREE.MeshBasicMaterial({color:"#ffd88d",toneMapped:false});
    for (const gap of COURSE_GAPS) for (const [s, landing] of [[gap.s - .5, false], [gap.endS + .5, true]]) {
        const p = sampleTrack(s), stripe = new THREE.Mesh(new THREE.BoxGeometry(p.halfWidth*2,.055,.32), cueMaterial);
        stripe.name = landing ? "Landing threshold" : "Launch lip";
        stripe.position.copy(trackPoint(p, 0, .06)); stripe.quaternion.copy(trackQuaternion(p));
        cues.add(stripe);
        // Three chevrons on the deck lead the eye toward the physical opening.
        for (let i = 0; i < 3; i++) {
            const q = sampleTrack(s + (landing ? 1 : -1)*(3+i*2));
            for (const side of [-1,1]) {
                const chevron = new THREE.Mesh(new THREE.BoxGeometry(1.55,.045,.19),cueMaterial);
                chevron.position.copy(trackPoint(q, side*.6, .07));
                chevron.quaternion.copy(trackQuaternion(q,side*.58)); cues.add(chevron);
            }
        }
    }
    group.add(cues);
    const capacity = 48, xyz = new Float32Array(capacity*3), velocity = new Float32Array(capacity*3), life = new Float32Array(capacity);
    const geometry = new THREE.BufferGeometry();
    const attribute = new THREE.BufferAttribute(xyz,3).setUsage(THREE.DynamicDrawUsage);
    geometry.setAttribute("position",attribute); geometry.setDrawRange(0,0);
    const particles = new THREE.Points(geometry,new THREE.PointsMaterial({color:"#a6fff1",size:.14,
        transparent:true,opacity:.9,depthWrite:false,toneMapped:false,blending:THREE.AdditiveBlending}));
    particles.frustumCulled=false; particles.name="Collected gate impulse particles"; group.add(particles);
    const halo = new THREE.Mesh(new THREE.TorusGeometry(1,.055,5,32), new THREE.MeshBasicMaterial({
        color:"#a6fff1",transparent:true,opacity:0,depthWrite:false,toneMapped:false,blending:THREE.AdditiveBlending}));
    halo.visible=false; group.add(halo); scene.add(group);
    let count=0,lastHits=0,lastLap=0,bursts=0,previousAirborne=false,landingPulse=0,landingBursts=0;
    function burst(origin,point,amount) {
        for(let j=0;j<amount && count<capacity;j++) {
            const i=count++,angle=j/amount*Math.PI*2;
            xyz.set(origin.toArray(),i*3);
            const n=Math.cos(angle)*5, u=Math.sin(angle)*5;
            velocity.set([point.nx*n+point.ux*u,point.ny*n+point.uy*u,point.nz*n+point.uz*u],i*3);
            life[i]=.5+(j%3)*.08;
        }
        bursts++;
    }
    function update(car,dt,{enabled=true,reduced=false,quality="high"}={}) {
        const step=Math.min(dt,.05), hits=car.ringHits ?? 0;
        if (car.s < lastLap || hits < lastHits) {
            for (const gate of gates) gate.pulse=0;
        }
        if (hits>lastHits) {
            const gate=gates.find(g=>g.definition.id === car.lastRing?.id) ?? gates[0];
            if (gate) {
                gate.pulse=1;
                halo.position.copy(gate.node.position); halo.quaternion.copy(gate.node.quaternion);
                halo.scale.setScalar(gate.definition.radius); halo.material.color.set("#a6fff1");halo.material.opacity=.9;
                halo.visible=true;
                if (!reduced && quality!=="low") burst(gate.node.position,sampleTrack(gate.definition.s),32);
            }
        }
        if (previousAirborne && !car.airborne && enabled) {
            landingPulse=1; landingBursts++;
            const landing=sampleTrack(car.s);
            halo.position.copy(trackPoint(landing,car.d,.11));halo.quaternion.copy(trackQuaternion(landing));
            halo.rotateX(-Math.PI/2);halo.scale.setScalar(1.15);halo.material.color.set("#ffcf96");halo.material.opacity=.64;halo.visible=true;
            if (!reduced && quality!=="low") burst(trackPoint(sampleTrack(car.s),car.d,.12),sampleTrack(car.s),16);
        }
        previousAirborne=!!car.airborne; lastHits=hits;lastLap=car.s;
        for(const gate of gates) {
            gate.pulse=Math.max(0,gate.pulse-step*1.6);
            for(const material of gate.emission) {
                material.emissive.set(gate.pulse>0 ? "#a2ffe7" : "#73dfff");
                material.emissiveIntensity=gate.pulse>0 ? 2+gate.pulse*3 : 1.65;
            }
        }
        halo.material.opacity=Math.max(0,halo.material.opacity-step*1.5);
        halo.visible=enabled && halo.material.opacity>0;
        if (!reduced) halo.scale.multiplyScalar(1+step*.8);
        for(let i=0;i<count;) {
            life[i]-=step;
            if (life[i]<=0) {
                count--; xyz.copyWithin(i*3,count*3,count*3+3);velocity.copyWithin(i*3,count*3,count*3+3);life[i]=life[count];continue;
            }
            for(let a=0;a<3;a++)xyz[i*3+a]+=velocity[i*3+a]*step;
            i++;
        }
        geometry.setDrawRange(0,count); attribute.needsUpdate=count>0;
        particles.visible=enabled && !reduced && quality!=="low" && count>0;
        landingPulse=Math.max(0,landingPulse-step*3);
    }
    return {update,landingWeight:()=>landingPulse,read(camera) {return {version:COURSE_VERSION,loop:COURSE_LOOP,loops:COURSE_LOOPS,gaps:COURSE_GAPS,
        gates:gates.map(({definition,node,pulse})=>{
            const screen=node.position.clone().project(camera);
            return {id:definition.id,s:definition.s,position:node.position.toArray(),pulse,
                visible:Math.abs(screen.x)<1 && Math.abs(screen.y)<1 && screen.z>-1 && screen.z<1};
        }),particles:count,bursts,landingBursts,landingPulse};}};
}
