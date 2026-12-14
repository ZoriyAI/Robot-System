import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { createScenery } from "./scenery.mjs";
import { createOrbit } from "./orbit.mjs";
import { serviceLighting } from "./service-lighting.mjs";
import { exhaustWake } from "./flight-effects.mjs";
import { trackPoint, trackQuaternion, createCourseVisuals } from "./course-visuals.mjs";
import { sampleTrack, TRACK_LENGTH, TURN_ENTRIES } from "./simulation.mjs";
import { ROAD_PADS } from "./road-features.mjs";
import { COURSE_GAPS, SPACE_RINGS, COURSE_ID } from "./space-course.mjs";
import { cinematicOutput, makeSpeedStreaks, runwayPools } from "./race-effects.mjs";
import bikeFile from "../models/iskra-01-r2-baked.glb";
import gateFile from "../models/dock-17-start.glb";
import boostPadFile from "../art/blender-pads/boost_pad_blender.glb";
import coolingPadFile from "../art/blender-pads/cooling_pad_blender.glb";
import beaconFile from "../models/braking_beacon.glb";
import repairBerthFile from "../models/dock17-tern-repair-baked.glb";
import instrumentFile from "../models/iskra-instrument.glb";
import deckAlbedoFile from "../art/blender-materials/graphite-deck-albedo.webp";
import ceramicAlbedoFile from "../art/blender-materials/warm-ceramic-albedo.webp";
import berthLightFile from "../art/tern-static-irradiance.webp";
import runwayPoolFile from "../art/blender-lighting/runway-pool.png";
import nebulaFile from "../art/blender-lighting/nebula-dust.webp";
import portalFile from "../art/blender-lighting/service-portal.glb";
import portalBake from "../art/blender-lighting/service-portal-diffuse.webp";
import deckResponseFile from "../art/blender-lighting/deck-response.webp";
import contactFile from "../art/blender-lighting/iskra-contact.webp";

const vec = (x, y, z) => new THREE.Vector3(x, y, z);
const color = (hex) => new THREE.Color(hex);
const clamp = THREE.MathUtils.clamp;
const angle = (point) => Math.atan2(point.tx, point.tz);
const maintenanceFrames = [.15, .405, .64, .88].map(fraction => fraction * TRACK_LENGTH);

async function loadSurfaceTexture(url, label, repeat = true) {
    try {
        const map = await new THREE.TextureLoader().loadAsync(url);
        map.colorSpace = THREE.SRGBColorSpace;
        if (repeat) map.wrapS = map.wrapT = THREE.RepeatWrapping;
        else map.flipY = false;
        map.anisotropy = 4;
        return map;
    } catch (error) {
        console.warn("Dock-17 texture unavailable; retained authored material", {label,error:String(error)});
        return null;
    }
}

function surfaceUVs(geometry, metresPerTile) {
    // The glTF UV atlas serves AO and light. Tiled paint and metal keep their own UV channel.
    if (geometry.getAttribute("uv1")) return;
    const positions = geometry.getAttribute("position"), normals = geometry.getAttribute("normal");
    const uv = new Float32Array(positions.count*2);
    for (let i=0; i<positions.count; i++) {
        const x=positions.getX(i), y=positions.getY(i), z=positions.getZ(i);
        const nx=Math.abs(normals.getX(i)), ny=Math.abs(normals.getY(i)), nz=Math.abs(normals.getZ(i));
        const u=nx>ny && nx>nz ? z : x;
        const v=ny>nx && ny>nz ? z : y;
        uv[i*2]=u/metresPerTile;
        uv[i*2+1]=v/metresPerTile;
    }
    geometry.setAttribute("uv1",new THREE.Float32BufferAttribute(uv,2));
}

function worldMaterials(model, albedos, tileSize) {
    model.traverse(part => {
        if (!part.isMesh || !part.material.isMeshStandardMaterial) return;
        const name=part.material.name.toLowerCase();
        const ceramic=name.includes("ceramic");
        const graphite=name.includes("graphite") || name.includes("structural") || name.includes("anodised");
        const map=ceramic ? albedos.ceramic : graphite ? albedos.deck : null;
        if (!map) return;
        surfaceUVs(part.geometry,tileSize);
        part.material=part.material.clone();
        part.material.map=map;
        part.material.roughness=ceramic ? .62 : .54;
        part.material.metalness=ceramic ? .16 : .62;
        // Preserve the authored palette while letting the generated albedo carry its real value.
        part.material.color.lerp(color("#ffffff"),ceramic ? .35 : .25);
    });
}

function repairBerth(model, lightmap, sector = maintenanceFrames[0]) {
    // Tern /17 is an authored metre-scale asset: +Y up, open facade toward local +Z.
    const group = new THREE.Group();
    group.name = "Tern /17 repair berth";
    const point = sampleTrack(sector);
    const scale = .75;
    group.scale.setScalar(scale);
    // The right normal points outside the first straight. Face the open bay toward the road.
    group.rotation.y = Math.atan2(-point.nx, -point.nz);
    group.position.copy(trackPoint(point, point.halfWidth + 27, -8));
    group.add(model);
    group.updateMatrixWorld(true);
    const bounds = new THREE.Box3().setFromObject(group, true);
    let clearance = Infinity;
    // AABB distance is conservative for this rotated landmark and covers every route sector,
    // including the opposite straight. It also protects the braking-beacon shoulder corridor.
    for (let s = 0; s < TRACK_LENGTH; s += .5) {
        const p = sampleTrack(s);
        const dx = Math.max(bounds.min.x - p.x, 0, p.x - bounds.max.x);
        const dz = Math.max(bounds.min.z - p.z, 0, p.z - bounds.max.z);
        clearance = Math.min(clearance, Math.hypot(dx, dz) - p.halfWidth);
    }
    if (clearance < 7) throw new Error("Tern /17 berth intrudes into the protected track shoulder.");
    let lightmapped = 0;
    model.traverse(part => {
        if (!part.isMesh) return;
        part.castShadow = part.material.emissive?.getHex() === 0;
        part.receiveShadow = part.material.isMeshStandardMaterial;
        if (part.material.aoMap) part.material.aoMapIntensity = .24;
        if (lightmap && part.material.isMeshStandardMaterial && part.geometry.hasAttribute("uv")
            && part.material.emissive.getHex() === 0) {
            part.material.lightMap = lightmap;
            // Decode the bake's normalized exposure, then blend a quarter-strength fill with the moving sun.
            part.material.lightMapIntensity = 24.743 * .24;
            lightmapped++;
        }
    });
    return {group,sector,clearance,bounds,lightmapped};
}

function countBakedOcclusion(model) {
    let count = 0;
    model.traverse(part => { if (part.isMesh && part.material.aoMap) count++; });
    return count;
}

function dockOcclusion(distance, frames = maintenanceFrames) {
    let shade = 1;
    for (const anchor of frames) {
        const delta = Math.abs(distance - anchor);
        const near = Math.min(delta, TRACK_LENGTH - delta);
        const cover = 1 - THREE.MathUtils.smoothstep(near, 1.7, 10);
        shade -= cover * .27;
    }
    return shade;
}

function cornerBoards(beacon) {
    const group = new THREE.Group();
    const entries = TURN_ENTRIES.flatMap(entry => [112, 56].map(distance => sampleTrack(entry-distance)));
    beacon.updateMatrixWorld(true);
    beacon.traverse(part => {
        if (!part.isMesh) return;
        const instances = new THREE.InstancedMesh(part.geometry, part.material, entries.length);
        instances.castShadow = part.material.emissive?.getHex() === 0;
        instances.receiveShadow = part.material.isMeshStandardMaterial;
        const mount = new THREE.Object3D();
        for (const [index, entry] of entries.entries()) {
            mount.position.copy(trackPoint(entry, entry.halfWidth + .86, .01));
            mount.quaternion.copy(trackQuaternion(entry));
            mount.updateMatrix();
            instances.setMatrixAt(index, new THREE.Matrix4().multiplyMatrices(mount.matrix,part.matrixWorld));
        }
        instances.computeBoundingSphere();
        group.add(instances);
    });
    return group;
}

function placePads(models) {
    const group = new THREE.Group();
    for (const pad of ROAD_PADS) {
        const node = new THREE.Group();
        const model = models[pad.kind].scene.clone();
        const box = new THREE.Box3().setFromObject(model, true);
        const size = box.getSize(new THREE.Vector3());
        const center = box.getCenter(new THREE.Vector3());
        model.scale.set(pad.width/size.x, 1, pad.length/size.z);
        model.position.set(-center.x*model.scale.x, -box.min.y, -center.z*model.scale.z);
        model.traverse(part => {
            if (part.isMesh && part.material.isMeshStandardMaterial) part.receiveShadow = true;
        });
        const point = sampleTrack(pad.s);
        node.position.copy(trackPoint(point, pad.d, .021));
        node.quaternion.copy(trackQuaternion(point));
        node.name = pad.id;
        node.add(model);
        group.add(node);
    }
    return group;
}

function surfaceMap() {
    const tile = document.createElement("canvas");
    tile.width = tile.height = 256;
    const ink = tile.getContext("2d");
    ink.fillStyle = "#e2e5e6";
    ink.fillRect(0,0,256,256);
    const metal = ink.createLinearGradient(0,0,256,0);
    metal.addColorStop(0,"#bac3c8");
    metal.addColorStop(.13,"#e9eded");
    metal.addColorStop(.49,"#d4dcdf");
    metal.addColorStop(.88,"#e1e6e8");
    metal.addColorStop(1,"#bac3c8");
    ink.fillStyle = metal;
    ink.fillRect(0,0,256,256);
    // Broad plates read at racing speed; fine scratches only appear in the foreground.
    ink.fillStyle = "#6e818d";
    ink.fillRect(0,0,256,4);
    ink.fillStyle = "#eef5f8";
    ink.fillRect(0,4,256,1);
    for (const x of [43, 128, 212]) {
        ink.fillStyle = "#8c9da7";
        ink.fillRect(x, 0, 2, 256);
        ink.fillStyle = "#edf2f4";
        ink.fillRect(x+2, 0, 1, 256);
    }
    for (let i = 0; i < 3200; i++) {
        const x = (i * 739 + i*i*3) % 256, y = (i * 107 + i*i*5) % 256;
        ink.fillStyle = i % 2 ? "#ffffff2b" : "#33444d15";
        ink.fillRect(x, y, 1, 1 + i%3);
    }
    ink.fillStyle = "#85949e";
    for (const x of [35, 50, 120, 136, 205, 220]) {
        ink.fillRect(x, 10, 2, 5);
        ink.fillRect(x, 241, 2, 5);
    }
    ink.fillStyle = "#899aa3";
    for (let i = 0; i < 5; i++) ink.fillRect(8, 110 + i*5, 15, 2);
    ink.fillStyle = "#c3cdd2";
    ink.fillRect(226, 90, 18, 70);
    const map = new THREE.CanvasTexture(tile);
    map.wrapT = THREE.RepeatWrapping;
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 4;
    return map;
}

function road(deckAlbedo = null, frames = maintenanceFrames, deckResponse = null) {
    const stations = Math.ceil(TRACK_LENGTH / .8);
    const distances = [...new Set([...Array.from({length:stations+1},(_,i)=>i*TRACK_LENGTH/stations),
        ...COURSE_GAPS.flatMap(gap=>[gap.s,gap.endS])])].sort((a,b)=>a-b);
    const points = distances.map(sampleTrack);
    const track = new THREE.Group();
    const plating = deckAlbedo || surfaceMap();
    const relay=COURSE_ID==="relay",eclipse=COURSE_ID==="eclipse";
    function ribbon(from, to, height, tint, glow = false, map = null, farHeight = height) {
        const positions = [], colors = [], indices = [], uv = [];
        for (const [i, point] of points.entries()) {
            const light = 1 + Math.sin(i * 2.71) * .047;
            const surface = color(tint).multiplyScalar(glow ? 1 : light * dockOcclusion(distances[i],frames));
            for (const [edge, offset] of [from(point), to(point)].entries()) {
                positions.push(...trackPoint(point, offset, edge ? farHeight : height).toArray());
                colors.push(surface.r, surface.g, surface.b);
            }
            const repeat = distances[i] / TRACK_LENGTH * Math.round(TRACK_LENGTH / 11.5);
            uv.push(0, repeat, 1, repeat);
            if (i < points.length-1 && !sampleTrack((distances[i]+distances[i+1])/2).deckGap)
                indices.push(2*i, 2*i+1, 2*i+2, 2*i+2, 2*i+1, 2*i+3);
        }
        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
        geometry.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
        geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
        geometry.setIndex(indices);
        geometry.computeVertexNormals();
        const material = glow ? new THREE.MeshBasicMaterial({ vertexColors: true }) :
            new THREE.MeshStandardMaterial({ vertexColors: true, roughness: map ? (relay ? .42 : .76) : .49,
                metalness: map ? (relay ? .64 : .29) : .65, map:map || deckAlbedo, roughnessMap: map ? deckResponse : null, bumpMap: map ? deckResponse : null, bumpScale: .044,
                side: farHeight === height ? THREE.FrontSide : THREE.DoubleSide });
        const deck = new THREE.Mesh(geometry, material);
        deck.receiveShadow = !glow && farHeight === height;
        track.add(deck);
    }
    ribbon((p) => -p.halfWidth, (p) => p.halfWidth, 0, relay ? "#627c8f" : eclipse ? "#5b4840" : deckAlbedo ? "#34424e" : "#283d4b", false, plating);
    ribbon((p) => -p.halfWidth - .34, (p) => -p.halfWidth + .57, .065, "#556574");
    ribbon((p) => p.halfWidth - .57, (p) => p.halfWidth + .34, .065, "#556574");
    ribbon((p) => -p.halfWidth - .12, (p) => -p.halfWidth + .02, .087, eclipse ? "#ffd99c" : "#5de4ef", true);
    ribbon((p) => p.halfWidth - .02, (p) => p.halfWidth + .12, .087, relay ? "#e5f6ff" : "#f9ac69", true);
    // A visible deck edge gives the elevated ribbon weight against the orbital background.
    ribbon((p) => -p.halfWidth - .34, (p) => -p.halfWidth - .34, .045, "#253746", false, null, -1.15);
    ribbon((p) => p.halfWidth + .34, (p) => p.halfWidth + .34, .045, "#253746", false, null, -1.15);
    ribbon((p) => -p.halfWidth - .42, (p) => -p.halfWidth - .16, -.70, "#192a39");
    ribbon((p) => p.halfWidth + .16, (p) => p.halfWidth + .42, -.70, "#192a39");

    const marks = [];
    for (let s = 10; s < TRACK_LENGTH; s += 10) {
        const p = sampleTrack(s);
        if (p.deckGap) continue;
        for (const offset of [-p.halfWidth + .98, p.halfWidth - .98]) marks.push([p, offset, .09, .28, 1.6, "#a2b4b9"]);
        if (p.curvature) marks.push([p, -p.halfWidth + 1.65, .03, .35, 1.6, "#ffb56d"]);
        if (s % 20 === 0) marks.push([p, 0, .014, .07, 2.8, "#648390"]);
    }
    // Closely spaced fixed reflectors give the eye a speed reference at the sides of the view.
    for (let s = 4; s < TRACK_LENGTH; s += 8) {
        const p = sampleTrack(s);
        if (p.deckGap) continue;
        marks.push([p,-p.halfWidth+.42,.093,.16,.52,"#90d4e9"]);
        marks.push([p,p.halfWidth-.42,.093,.16,.52,"#e5b491"]);
    }
    for (const edge of [-1, 1]) {
        for (const s of TURN_ENTRIES) {
            const p = sampleTrack(s - 68);
            marks.push([p, edge * (p.halfWidth - 1.35), .058, .75, 4.8, "#ffb568"]);
        }
    }
    for (let i = 0; i < 14; i++) marks.push([sampleTrack(.28), i * .87 - 5.65, .025, .72, .55,
        i % 2 ? "#e7ffff" : "#34535f"]);
    const laneMarks = new THREE.InstancedMesh(new THREE.BoxGeometry(1,.024,1),
        new THREE.MeshStandardMaterial({ color: "#fff", roughness:.84 }), marks.length);
    laneMarks.receiveShadow = true;
    const mark = new THREE.Object3D();
    for (const [i, [p, d, y, wide, long, tint]] of marks.entries()) {
        mark.position.copy(trackPoint(p, d, y));
        mark.quaternion.copy(trackQuaternion(p));
        mark.scale.set(wide, 1, long);
        mark.updateMatrix();
        laneMarks.setMatrixAt(i, mark.matrix);
        laneMarks.setColorAt(i, color(tint));
    }
    track.add(laneMarks);
    return track;
}

function engineHaloMap() {
    const tile = document.createElement("canvas");
    tile.width = tile.height = 64;
    const ink = tile.getContext("2d");
    const glow = ink.createRadialGradient(32,32,0,32,32,32);
    glow.addColorStop(0,"#ffffffdb");
    glow.addColorStop(.23,"#ffffff70");
    glow.addColorStop(.63,"#ffffff19");
    glow.addColorStop(1,"#ffffff00");
    ink.fillStyle = glow;
    ink.fillRect(0,0,64,64);
    const map = new THREE.CanvasTexture(tile);
    map.colorSpace = THREE.SRGBColorSpace;
    return map;
}

function jet(tint, origin, softGlow) {
    const group = new THREE.Group();
    group.position.copy(origin);
    const flame = new THREE.Mesh(new THREE.ConeGeometry(.095, 1, 10, 1, true),
        new THREE.MeshBasicMaterial({ color: tint, transparent: true, opacity: .5, side: THREE.DoubleSide,
            blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
    flame.rotation.x = -Math.PI / 2;
    group.add(flame);
    const core = new THREE.Mesh(new THREE.ConeGeometry(.043, 1, 8, 1, true),
        new THREE.MeshBasicMaterial({ color: "#d9faff", transparent: true, opacity: .72,
            side: THREE.DoubleSide, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
    core.rotation.x = -Math.PI / 2;
    group.add(core);
    const halo = new THREE.Sprite(new THREE.SpriteMaterial({ color: tint, map: softGlow,
        transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
    halo.position.z = -.28;
    group.add(halo);
    return { group, flame, core, halo };
}

function finishCraft(model, tint) {
    // Respect the authored GLB batches, sockets and texture ownership. Clone only materials.
    model.traverse(part => {
        if (!part.isMesh || !part.material.isMeshStandardMaterial) return;
        const source=part.material;
        const name=source.name.toLowerCase();
        const painted=name.includes("blue")||name.includes("ceramic")||name.includes("cockpit glass");
        let material;
        if(painted){
            material=new THREE.MeshPhysicalMaterial({
                name:source.name,color:source.color,map:source.map,aoMap:source.aoMap,
                aoMapIntensity:source.aoMapIntensity,normalMap:source.normalMap,normalScale:source.normalScale,
                roughness:source.roughness,metalness:source.metalness,vertexColors:source.vertexColors,
                side:source.side,transparent:source.transparent,opacity:source.opacity,alphaTest:source.alphaTest,
                clearcoat:name.includes("ceramic")?.28:.57,clearcoatRoughness:name.includes("cockpit glass")?.15:.28,
            });
        } else material=source.clone();
        part.material = material;
        if (name.includes("blue")) {
            material.color.set(tint);
            material.roughness = .31;
            material.metalness = .48;
        } else if (name.includes("midnight")) {
            material.color.set("#273541");
            material.roughness = .38;
            material.metalness = .3;
        } else if (name.includes("titanium")) {
            material.color.set("#b4bdc6");
            material.roughness = .29;
            material.metalness = .78;
        } else if (name.includes("canopy") || name.includes("cockpit glass")) {
            material.color.set("#163c50");
            material.roughness = .16;
            material.metalness = .66;
        } else if (name.includes("ion")) {
            material.emissiveIntensity = 1.15;
        } else if (name.includes("signal")) {
            material.emissiveIntensity = .9;
        }
    });
}

function telemetryInstrument(model) {
    // Blender module: +Y up, +Z forward, underside origin. Bar pivots stay at the left edge.
    model.name = "Iskra live telemetry instrument";
    model.position.set(0,.84,-1.18);
    model.rotation.x = -.25;
    const channels = ["BOOST","HEAT"].map(name => {
        const mesh=model.getObjectByName(name);
        if (!mesh?.isMesh || !mesh.material.isMeshStandardMaterial)
            throw new Error("Iskra telemetry asset is missing its "+name+" PBR bar.");
        mesh.material=mesh.material.clone();
        mesh.material.emissiveIntensity=.06;
        return mesh;
    });
    const state={mode:"standby",boost:null,heat:null};
    function update(car, racing) {
        state.mode=racing && !car.finished ? "live" : "standby";
        state.boost=clamp(car.boost,0,1);
        state.heat=clamp(car.heat,0,1);
        for (const [i,mesh] of channels.entries()) {
            const value=i ? state.heat : state.boost;
            mesh.visible=value>0;
            mesh.scale.x=Math.max(.001,value);
            mesh.material.emissiveIntensity=state.mode==="live" ? (i && value>.8 ? 1.6 : .85) : .06;
        }
    }
    return {model,update,read(camera) {
        const p=model.getWorldPosition(vec(0,0,0)).project(camera);
        return {...state,channels:channels.map(mesh=>({name:mesh.name,valueScale:mesh.scale.x,
            visible:mesh.visible,emissiveIntensity:mesh.material.emissiveIntensity})),playerOnly:true,x:p.x,y:p.y,
            visible:Math.abs(p.x)<1 && Math.abs(p.y)<1 && p.z>-1 && p.z<1};
    }};
}

function wallSparks() {
    const capacity=32, storage=new Float32Array(capacity*7);
    const positions=storage.subarray(0,capacity*3);
    const velocity=storage.subarray(capacity*3,capacity*6);
    const life=storage.subarray(capacity*6);
    const geometry=new THREE.BufferGeometry();
    const attribute=new THREE.BufferAttribute(positions,3).setUsage(THREE.DynamicDrawUsage);
    geometry.setAttribute("position",attribute);
    geometry.setDrawRange(0,0);
    const points=new THREE.Points(geometry,new THREE.PointsMaterial({color:"#ffd69c",size:.065,
        transparent:true,opacity:.86,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false}));
    points.name="Player wall-contact sparks";
    points.frustumCulled=false;
    let count=0,cooldown=0,bursts=0;
    function clear() {count=0;cooldown=0;geometry.setDrawRange(0,0);points.visible=false;}
    function update(car,p,dt,enabled) {
        if (!enabled) {clear();return;}
        const step=clamp(dt,0,.05);
        cooldown=Math.max(0,cooldown-step);
        for (let i=0; i<count;) {
            life[i]-=step;
            if (life[i]<=0) {
                count--;
                life[i]=life[count];
                for(let axis=0;axis<3;axis++) {
                    positions[i*3+axis]=positions[count*3+axis];
                    velocity[i*3+axis]=velocity[count*3+axis];
                }
                continue;
            }
            velocity[i*3+1]-=5*step;
            for(let axis=0;axis<3;axis++) positions[i*3+axis]+=velocity[i*3+axis]*step;
            i++;
        }
        // hit is reset to 1 by the simulation only on actual wall contact, then decays.
        if(car.hit>=.98 && car.speed>2 && cooldown===0) {
            const side=car.d<0 ? -1 : 1;
            for(let j=0;j<8 && count<capacity;j++) {
                const i=count++,spread=(j-3.5)*.16;
                positions[i*3]=p.x+p.nx*side*(p.halfWidth-.12);
                positions[i*3+1]=p.y+.38+side*p.halfWidth*Math.tan(p.bank);
                positions[i*3+2]=p.z+p.nz*side*(p.halfWidth-.12);
                velocity[i*3]=-p.tx*(2+j*.35)-p.nx*side*(1.2+Math.abs(spread));
                velocity[i*3+1]=.8+(j%3)*.65;
                velocity[i*3+2]=-p.tz*(2+j*.35)-p.nz*side*(1.2+Math.abs(spread));
                life[i]=.22+(j%3)*.045;
            }
            cooldown=.085;
            bursts++;
        }
        geometry.setDrawRange(0,count);
        points.visible=count>0;
        if(count) attribute.needsUpdate=true;
    }
    clear();
    return {points,update,clear,read:()=>({active:count,capacity,bursts,bufferBytes:storage.byteLength})};
}

function recordedGhost(source, scene) {
    let node=null, meshes=0, pose=null;
    function update(value) {
        const valid=value && Number.isFinite(value.s) && Number.isFinite(value.d)
            && Number.isFinite(value.heading) && Number.isFinite(value.roll);
        if (!valid) {
            if (node) node.visible=false;
            pose=null;
            return;
        }
        if (!node) {
            node=new THREE.Group();
            node.name="Personal recorded Iskra ghost";
            const model=source.clone(true);
            const material=new THREE.MeshBasicMaterial({color:"#93e8f3",transparent:true,
                opacity:.24,depthWrite:false,toneMapped:false});
            // Three outer-body batches retain the original silhouette. Geometry stays shared;
            // tiny lamps, cockpit interiors and radiator layers add neither clutter nor draws.
            model.traverse(part=>{
                if (!part.isMesh) return;
                const name=part.name.toLowerCase();
                const shell=name.includes("ceramic") || name.includes("blue") || name.includes("frame");
                part.visible=shell;
                part.castShadow=part.receiveShadow=false;
                if (shell) {part.material=material;meshes++;}
            });
            node.add(model);
            scene.add(node);
        }
        const p=sampleTrack(value.s);
        node.position.copy(trackPoint(p,value.d,.30));
        if(value.airborne) node.position.y=p.y+(value.height ?? 0)+.30;
        node.quaternion.copy(trackQuaternion(p,value.heading,value.roll));
        node.visible=true;
        pose={s:value.s,d:value.d,heading:value.heading,roll:value.roll};
    }
    return {update,read(camera) {
        if (!node || !pose) return {allocated:!!node,enabled:false,meshes,pose:null,inFrame:false};
        const projected=node.position.clone().project(camera);
        return {allocated:true,enabled:node.visible,meshes,
            pose:{s:pose.s,d:pose.d,heading:pose.heading,roll:pose.roll},
            x:projected.x,y:projected.y,
            inFrame:node.visible && Math.abs(projected.x)<1 && Math.abs(projected.y)<1 && projected.z>-1 && projected.z<1};
    }};
}

function deferredRepairBerth(loader, albedos, scene, bakedLighting, frames = maintenanceFrames) {
    let berth=null,status="deferred",attempts=0,decodeMs=null,pending=null,wanted=false;
    function update(quality,state) {
        wanted=quality!=="low";
        if (berth) berth.group.visible=wanted;
        if (status!=="deferred" || !wanted || (state!=="countdown" && state!=="race")) return pending;
        status="loading";
        attempts++;
        const started=performance.now();
        pending=(async()=>{
            // Embedded data stays in the one-file artifact, but parsing/AO image decoding and
            // lightmap decoding start only in Standard's countdown/race warm window.
            const [asset,light]=await Promise.all([
                loader.loadAsync(repairBerthFile),
                loadSurfaceTexture(berthLightFile,"Tern baked irradiance",false),
            ]);
            if (!light) throw new Error("Tern optional irradiance did not decode.");
            worldMaterials(asset.scene,albedos,5);
            const ready=repairBerth(asset.scene,light,frames[0]);
            ready.group.visible=wanted;
            bakedLighting.berthAO=countBakedOcclusion(asset.scene);
            bakedLighting.berthLightmaps=ready.lightmapped;
            scene.add(ready.group);
            berth=ready;
            status="ready";
        })().catch(error=>{
            status="failed";
            console.warn("Dock-17 optional repair berth unavailable; retained base shipyard",{error:String(error)});
        }).finally(()=>{decodeMs=performance.now()-started;});
        return pending;
    }
    return {update,read(camera) {
        const base={name:"Tern /17 repair berth",sector:frames[0],status,attempts,decodeMs};
        if (!berth) return {...base,enabled:false,shoulderClearance:null,x:null,y:null,visible:false};
        const p=berth.bounds.getCenter(vec(0,0,0)).project(camera);
        return {...base,enabled:berth.group.visible,shoulderClearance:berth.clearance,x:p.x,y:p.y,
            visible:berth.group.visible && Math.abs(p.x)<1 && Math.abs(p.y)<1 && p.z>-1 && p.z<1};
    }};
}

function placeHabitat(model) {
    const sector=TURN_ENTRIES[0]+35,p=sampleTrack(sector),across=p.halfWidth+90;
    const group=new THREE.Group();
    group.name="Lark Stack optional habitation";
    group.scale.setScalar(.7);
    group.rotation.y=Math.atan2(-p.nx,-p.nz);
    group.position.copy(trackPoint(p,across,0));
    // This distant dock has its own world elevation; do not extend the banked road plane 96 m.
    group.position.y=p.y-12;
    group.add(model);
    let meshes=0;
    model.traverse(part=>{
        if(part.isLight) throw new Error("Optional habitat must not contain local lights.");
        if(!part.isMesh) return;
        if(Array.isArray(part.material) || part.material.transparent || part.material.opacity<1)
            throw new Error("Optional habitat must use opaque material batches.");
        part.castShadow=part.receiveShadow=false;
        meshes++;
    });
    if(meshes!==2) throw new Error("Optional habitat must contain exactly two opaque batches.");
    group.updateMatrixWorld(true);
    const bounds=new THREE.Box3().setFromObject(group,true);
    let clearance=Infinity;
    for(let s=0;s<TRACK_LENGTH;s+=.5) {
        const p=sampleTrack(s),dx=Math.max(bounds.min.x-p.x,0,p.x-bounds.max.x),
            dz=Math.max(bounds.min.z-p.z,0,p.z-bounds.max.z);
        clearance=Math.min(clearance,Math.hypot(dx,dz)-p.halfWidth);
    }
    if(clearance<7) throw new Error("Optional habitat intrudes into the protected road shoulder.");
    return {group,bounds,clearance,sector,across,meshes};
}

function deferredHabitat(loader,url,scene) {
    let status="deferred",habitat=null,pending=null,attempts=0,wanted=false;
    const configured=typeof url==="string" && url.length>0;
    function update(quality,state) {
        wanted=quality!=="low";
        if(habitat) habitat.group.visible=wanted;
        if(!configured || !wanted || status!=="deferred" || (state!=="countdown" && state!=="race")) return pending;
        status="loading";attempts++;
        pending=loader.loadAsync(url).then(asset=>{
            const ready=placeHabitat(asset.scene);
            ready.group.visible=wanted;
            scene.add(ready.group);
            habitat=ready;status="ready";
        }).catch(error=>{
            status="failed";
            console.warn("Dock-17 optional habitation unavailable; retained base shipyard",{error:String(error)});
        });
        return pending;
    }
    return {update,read(camera) {
        const base={configured,status,attempts,enabled:!!habitat?.group.visible};
        if(!habitat) return {...base,location:null,bounds:null,shoulderClearance:null,opaqueMeshes:0,inFrame:false};
        const p=habitat.bounds.getCenter(vec(0,0,0)).project(camera);
        return {...base,location:{sector:habitat.sector,across:habitat.across,
            position:habitat.group.position.toArray(),scale:.7},
            bounds:{min:habitat.bounds.min.toArray(),max:habitat.bounds.max.toArray()},
            shoulderClearance:habitat.clearance,opaqueMeshes:habitat.meshes,x:p.x,y:p.y,
            inFrame:habitat.group.visible && Math.abs(p.x)<1 && Math.abs(p.y)<1 && p.z>-1 && p.z<1};
    }};
}

export async function createVisual(canvas, { firstTurnLightingTrial = false, firstTurnHabitatUrl = null, bikeAssets = {}, courseAssets = {} } = {}) {
    // Explicit opt-in for the host's QA comparison. Default A keeps every established value.
    const trial=firstTurnLightingTrial===true;
    const frames=trial ? [220,...maintenanceFrames.slice(1)] : maintenanceFrames;
    const renderer = new THREE.WebGLRenderer({ antialias: true, canvas, powerPreference: "high-performance" });
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.02;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    renderer.shadowMap.type = THREE.PCFShadowMap;
    const camera = new THREE.PerspectiveCamera(70, 1, .065, 2800);
    const scene = new THREE.Scene();
    scene.background = color("#030912");
    scene.fog = new THREE.FogExp2("#0b1b2a", .00185);
    const courseStyle = COURSE_ID === "relay" ? {background:"#03101a",fog:"#143748",density:.0024,sun:"#c0e7ff",sky:"#a8ddf1",ground:"#16333b",fill:.65,environment:.65} :
        COURSE_ID === "eclipse" ? {background:"#25120e",fog:"#633926",density:.0016,sun:"#ffc080",sky:"#f5b37e",ground:"#322428",fill:.6,environment:.57} : null;
    if(courseStyle){scene.background.set(courseStyle.background);scene.fog.color.set(courseStyle.fog);scene.fog.density=courseStyle.density;}
    const sunRay = COURSE_ID === "eclipse" ? vec(-78,24,-40) : vec(-65,50,-24);
    const [deckAlbedo,ceramicAlbedo,poolTexture,nebulaTexture,portalTexture,deckResponse,contactTexture] = await Promise.all([
        loadSurfaceTexture(deckAlbedoFile,"graphite deck"),
        loadSurfaceTexture(ceramicAlbedoFile,"warm ceramic"),
        loadSurfaceTexture(runwayPoolFile,"baked runway light",false),
        loadSurfaceTexture(nebulaFile,"Blender nebula",false),
        loadSurfaceTexture(portalBake,"Blender service portal diffuse light",false),
        loadSurfaceTexture(deckResponseFile,"Blender deck relief and roughness"),
        new THREE.TextureLoader().loadAsync(contactFile),
    ]);
    const albedos={deck:deckAlbedo?.clone(),ceramic:ceramicAlbedo?.clone()};
    for (const map of Object.values(albedos)) {
        if (map) { map.channel = 1; map.needsUpdate = true; }
    }
    const orbit = createOrbit(nebulaTexture, sunRay.clone().normalize());
    if(courseStyle) {
        // Keep the original Orbital sky untouched. Other routes have their own sky palette.
        orbit.group.children[1].visible=false;
        orbit.group.children[0].traverse(part=>{
            if(part.isSprite){part.material.color.set(COURSE_ID==="eclipse" ? "#ffb56f" : "#85dbff");part.material.opacity*=.38;}
        });
    }
    if(deckResponse){deckResponse.colorSpace=THREE.NoColorSpace;deckResponse.needsUpdate=true;}
    scene.add(orbit.group, road(deckAlbedo,frames,deckResponse));
    if(COURSE_ID==="eclipse") {
        const sunGlow=new THREE.Sprite(new THREE.SpriteMaterial({map:engineHaloMap(),color:"#ffb468",transparent:true,opacity:.82,depthWrite:false,fog:false,blending:THREE.AdditiveBlending,toneMapped:false}));
        sunGlow.name="Eclipse sunset atmospheric glow";sunGlow.position.set(-850,180,-1050);sunGlow.scale.set(760,760,1);scene.add(sunGlow);
    }
    if (portalTexture) { portalTexture.flipY = true; portalTexture.needsUpdate = true; }
    const pools = poolTexture ? runwayPools(poolTexture) : null;
    if (pools) scene.add(pools);
    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const scenery = createScenery({ sampleTrack, length: TRACK_LENGTH, courseId:COURSE_ID,loader,assetUrl:courseAssets[COURSE_ID] });
    // Box instancing already has authored UVs. Do not touch unlit navigation/service emitters.
    scenery.group.traverse(part => {
        if (!part.isMesh || !part.material.isMeshStandardMaterial || !deckAlbedo) return;
        part.material.map=deckAlbedo;
        part.material.roughness=.58;
    });
    scene.add(scenery.group);
    const hemisphere = new THREE.HemisphereLight(courseStyle?.sky ?? "#9abddb", courseStyle?.ground ?? "#152534", courseStyle?.fill ?? (trial ? .38 : .34));
    const sun = new THREE.DirectionalLight(courseStyle?.sun ?? "#ffe4cb", COURSE_ID === "relay" ? 2.6 : 3.2);
    sun.position.copy(sunRay);
    const shadowSize = 1024;
    sun.shadow.mapSize.set(shadowSize,shadowSize);
    Object.assign(sun.shadow.camera,{left:-39,right:39,top:36,bottom:-36,near:16,far:152});
    sun.shadow.camera.updateProjectionMatrix();
    sun.shadow.normalBias = .026;
    sun.shadow.bias = -.00013;
    sun.shadow.radius = 1.12;
    const shadowRight=vec(0,1,0).cross(sunRay).normalize();
    const shadowUp=sunRay.clone().cross(shadowRight).normalize();
    const shadowSnap = (distance,span) => Math.round(distance*shadowSize/span)*span/shadowSize-distance;
    const bounce = new THREE.DirectionalLight("#8dbfff", .42);
    bounce.position.set(47, 13, 72);
    scene.add(hemisphere,sun,sun.target,bounce);
    const studio = new RoomEnvironment();
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(studio, .08).texture;
    scene.environmentIntensity = courseStyle?.environment ?? (trial ? .45 : .51);
    studio.dispose();
    pmrem.dispose();

    const [bike, gate, boost, cooling, beacon, instrumentAsset, portalAsset] = await Promise.all(
        [bikeFile,gateFile,boostPadFile,coolingPadFile,beaconFile,instrumentFile,portalFile].map(url => loader.loadAsync(url)),
    );
    const bakedLighting={bikeAO:countBakedOcclusion(bike.scene),berthAO:0,berthLightmaps:0};
    const landmark=deferredRepairBerth(loader,albedos,scene,bakedLighting,frames);
    const habitat=deferredHabitat(loader,firstTurnHabitatUrl,scene);
    const service = serviceLighting(portalAsset.scene,portalTexture);
    scene.add(placePads({boost,cooling}), cornerBoards(beacon.scene),service.group);
    const start = sampleTrack(0);
    gate.scene.quaternion.copy(trackQuaternion(start));
    gate.scene.position.copy(trackPoint(start, 0, 0));
    gate.scene.traverse(part => {
        if (!part.isMesh || !part.material.isMeshStandardMaterial) return;
        part.castShadow = part.material.emissive.getHex() === 0;
        part.receiveShadow = true;
    });
    scene.add(gate.scene);
    const course = await createCourseVisuals(loader,scene);
    const lights = [];
    for (let i = 1; i <= 4; i++) {
        const light = gate.scene.getObjectByName("start_signal_" + i);
        light.material = light.material.clone();
        lights.push(light.material);
    }
    bike.scene.updateMatrixWorld(true);
    const mounts = ["socket_thruster_L","socket_thruster_R"].map((socket) =>
        bike.scene.getObjectByName(socket).getWorldPosition(vec(0,0,0)));
    const colors = ["#5795b2","#b55c52","#b39d54","#8f76bc","#6aa592","#a781b6","#7898c4","#b87f60"];
    const engineColors = ["#71e9ff","#ff7e71","#ffe177","#cfa8ff","#95ffd6","#eb89dd","#8ab7ff","#ffae70"];
    const contactGeo = new THREE.PlaneGeometry(6.8,6.8).rotateX(-Math.PI/2);
    const softGlow = engineHaloMap();
    const contactMat = new THREE.MeshBasicMaterial({
        map: contactTexture, transparent: true, depthWrite: false, toneMapped: false,
    });
    function makeRig(i) {
        const node = new THREE.Group();
        const model = bike.scene.clone(true);
        finishCraft(model, colors[i]);
        worldMaterials(model,albedos,.8);
        const shell = [];
        model.traverse(part => {
            if (!part.isMesh || !part.material.isMeshStandardMaterial) return;
            part.castShadow = !part.material.transparent && part.material.emissive.getHex() === 0;
            part.receiveShadow = true;
            shell.push({part,caster:part.castShadow});
        });
        node.add(model);
        const thrusters = mounts.map((origin) => jet(engineColors[i],origin,softGlow));
        for (const { group } of thrusters) node.add(group);
        const contact = new THREE.Mesh(contactGeo, contactMat);
        scene.add(node, contact);
        return { node, model, shell, thrusters, contact };
    }
    const rigs = [0,1,2,3].map(makeRig);
    // One local engine spill, no shadow maps or full-screen effects. Keep the low tier light-free.
    const engineSpill = new THREE.PointLight(engineColors[0], 3, 6, 2);
    engineSpill.position.set(0, .28, -1.75);
    rigs[0].node.add(engineSpill);
    const instrument=telemetryInstrument(instrumentAsset.scene);
    rigs[0].node.add(instrument.model);
    const personalGhost=recordedGhost(bike.scene,scene);
    const sources=new Map([["iskra",Promise.resolve(bike.scene)]]);
    let moduleSource=null,selectionToken=0,selection={id:"iskra",requestedId:"iskra",status:"ready",levels:{},modules:[],error:null,requests:0};
    const moduleKeys={thrust:"Thruster",grip:"Stabilizer",braking:"Brake",boost:"Capacitor",cooling:"Cooling"};
    let upgrades=null;
    const disposeInstance=(model)=>{
        const materials=new Set();
        model.traverse(part=>{if(part.isMesh)for(const material of [].concat(part.material))materials.add(material);});
        for(const material of materials)material.dispose();
        // GLB source geometry/textures remain shared in the cache and with rival rigs.
    };
    async function selectBike({id="iskra",levels={}}={}) {
        if(!["iskra","vector","manta"].includes(id))throw new Error("Unknown visual bike: "+id);
        const token=++selectionToken;
        const normalized=Object.fromEntries(Object.keys(moduleKeys).map(key=>[key,Math.max(0,Math.min(3,Math.floor(Number(levels[key])||0)))]));
        selection={...selection,requestedId:id,status:"loading",levels:normalized,error:null};
        try {
            if(!sources.has(id)) {
                if(!bikeAssets[id])throw new Error("Missing configured bike asset URL: "+id);
                selection.requests++;
                const loading=loader.loadAsync(bikeAssets[id]).then(asset=>asset.scene);
                sources.set(id,loading);
                loading.catch(()=>{if(sources.get(id)===loading)sources.delete(id);});
            }
            const needsModules=Object.values(normalized).some(level=>level>0);
            if(needsModules && !moduleSource) {
                if(!bikeAssets.modules)throw new Error("Missing configured upgrade-module asset URL");
                selection.requests++;
                const loading=loader.loadAsync(bikeAssets.modules).then(asset=>asset.scene);
                moduleSource=loading;loading.catch(()=>{if(moduleSource===loading)moduleSource=null;});
            }
            const [source,modules]=await Promise.all([sources.get(id),needsModules?moduleSource:null]);
            if(token!==selectionToken)return {status:"superseded",id};
            source.updateMatrixWorld(true);
            const socketPositions=["socket_thruster_L","socket_thruster_R"].map(name=>{
                const socket=source.getObjectByName(name);
                if(!socket)throw new Error("Bike GLB lacks thruster socket: "+name);
                return socket.getWorldPosition(vec(0,0,0));
            });
            if(modules)for(const [key,name] of Object.entries(moduleKeys))
                if(normalized[key]&&!modules.getObjectByName(name))throw new Error("Upgrade GLB lacks named group: "+name);
            const next=source.clone(true);
            finishCraft(next,colors[0]);worldMaterials(next,albedos,.8);
            next.name="Selected bike: "+id;
            const shell=[];
            next.traverse(part=>{
                if(!part.isMesh)return;
                part.castShadow=!part.material.transparent && !part.material.emissive?.getHex();
                part.receiveShadow=true;shell.push({part,caster:part.castShadow});
            });
            const nextUpgrades=new THREE.Group();nextUpgrades.name="Selected functional upgrade modules";
            const moduleEvidence=[];
            if(modules)for(const [key,name] of Object.entries(moduleKeys)){
                const level=normalized[key];if(!level)continue;
                const authored=modules.getObjectByName(name);
                if(!authored)throw new Error("Upgrade GLB lacks named group: "+name);
                const part=authored.clone(true);part.name=name;
                part.scale.multiplyScalar(1+(level-1)*.1);
                part.traverse(mesh=>{
                    if(!mesh.isMesh)return;
                    mesh.material=mesh.material.clone();
                    mesh.material.color?.lerp(color(level===3?"#ffd195":level===2?"#99edff":"#a6c4d1"),.11*level);
                    mesh.userData.upgrade={key,level};
                    if(mesh.material.emissive?.getHex())mesh.material.emissiveIntensity*=1+level*.25;
                    mesh.castShadow=!mesh.material.transparent && !mesh.material.emissive?.getHex();mesh.receiveShadow=true;
                    shell.push({part:mesh,caster:mesh.castShadow});
                });
                nextUpgrades.add(part);moduleEvidence.push({key,name,level});
            }
            const rig=rigs[0],old=rig.model;
            rig.node.remove(old);rig.node.add(next);rig.model=next;rig.shell=shell;
            if(upgrades){rig.node.remove(upgrades);disposeInstance(upgrades);}
            upgrades=nextUpgrades;rig.node.add(upgrades);disposeInstance(old);
            for(const [index,position] of socketPositions.entries())rig.thrusters[index].group.position.copy(position);
            selection={...selection,id,status:"ready",modules:moduleEvidence,error:null};
            return {...selection};
        }catch(error){
            if(token!==selectionToken)return {status:"superseded",id};
            selection={...selection,status:"failed",error:String(error)};
            console.warn("Dock-17 selected bike unavailable; retained current model",{id,error:String(error)});
            return {...selection};
        }
    }

    const headlamps=[[-.58,"#ffdfae",28],[.58,"#b7e2ff",22]].map(([x,tint,intensity])=>{
        const lamp=new THREE.SpotLight(tint,intensity,14,.35,.72,2);
        lamp.name=x<0 ? "Warm port headlamp" : "Cool starboard headlamp";
        lamp.position.set(x,.42,1.5);
        lamp.target.position.set(x*1.2,-.25,10);
        rigs[0].node.add(lamp,lamp.target);
        return lamp;
    });
    const sparks=wallSparks();
    const speedFX=makeSpeedStreaks();
    const exhaust=exhaustWake();
    scene.add(sparks.points);
    scene.add(speedFX.streaks);
    scene.add(exhaust.wake);
    const cameraGrade = renderer.extensions.has("EXT_color_buffer_float") ? cinematicOutput(renderer, scene, camera) : null;
    let gradeActive = false;
    renderer.info.autoReset = false;

    let cameraReady = false, narrow = false, viewportKey = "";
    const cameraOffset = vec(0,0,0), lookOffset = vec(0,0,0), up = vec(0,1,0);
    const cameraRig = new THREE.PerspectiveCamera(), cameraTargetRotation = new THREE.Quaternion();
    const cameraLocalOffset = vec(0,0,0), cameraLocalAim = vec(0,0,0);
    const riderOrientation = new THREE.Quaternion();
    let frameEvidence = null;
    const desired = vec(0,0,0), aim = vec(0,0,0);
    let qaShadowLayer = "all";
    function resize(quality) {
        const width = canvas.clientWidth, height = canvas.clientHeight;
        const ratio = Math.min(devicePixelRatio, quality === "low" ? 1 : 1.5);
        const key = width + ":" + height + ":" + quality;
        if (key === viewportKey || height === 0) return;
        viewportKey = key;
        renderer.setPixelRatio(ratio);
        renderer.setSize(width, height, false);
        if (quality !== "low") cameraGrade?.resize(width, height, ratio);
        camera.aspect = width / height;
        narrow = camera.aspect < 1;
        camera.updateProjectionMatrix();
    }

    function render(race, { time, dt, state, countdown, reduced, quality, ghost = null }) {
        resize(quality);
        personalGhost.update(ghost);
        const active = state === "race" || state === "countdown" || state === "grid";
        instrument.update(race.player,state==="race");
        const litTier = quality !== "low";
        gradeActive = litTier && !!cameraGrade;
        if (pools) pools.visible = litTier;
        for(const lamp of headlamps) lamp.visible=litTier && active;
        if(COURSE_ID==="orbital"){landmark.update(quality,state);habitat.update(quality,state);}
        renderer.shadowMap.enabled = litTier;
        sun.castShadow = litTier && qaShadowLayer !== "contact";
        contactMat.opacity = litTier ? .77 : .82;
        scenery.update(time);
        while(rigs.length<race.cars.length)rigs.push(makeRig(rigs.length));
        for (const [i, rig] of rigs.entries()) {
            const car = race.cars[i];
            rig.node.visible = !!car && (state !== "menu" || i === 0);
            rig.contact.visible = rig.node.visible && qaShadowLayer !== "sun";
            if (!rig.node.visible) continue;
            const p = sampleTrack(car.s);
            const height = car.height ?? 0;
            const hover=.30 + Math.sin(time*7+i)*.027;
            const location = trackPoint(p, car.d,hover);
            if (car.airborne) location.y=(car.worldY ?? p.y+height)+hover;
            if (car.s < .01) location.addScaledVector(vec(p.tx,p.ty,p.tz), -car.grid);
            rig.node.position.copy(location);
            rig.node.quaternion.copy(trackQuaternion(p,car.heading,car.roll));
            // Free flight pitches toward velocity, while the course retains a stable roll frame.
            if (car.airborne) rig.node.rotateX(-Math.atan2(car.verticalSpeed ?? 0,Math.max(car.speed,1))*.6-(car.airPitch ?? 0));
            rig.contact.visible = rig.contact.visible && !p.deckGap && height < 3;
            rig.contact.position.copy(trackPoint(p,car.d,.037));
            rig.contact.quaternion.copy(trackQuaternion(p,car.heading));
            rig.contact.scale.setScalar(1 + height*.12);
            const flameLength = (car.boosting ? 2.65 : .62) * (reduced ? 1 : 1+.10*Math.sin(time*24+i));
            for (const { flame, core, halo } of rig.thrusters) {
                flame.scale.y = flameLength;
                flame.position.z = -flameLength/2;
                flame.material.opacity = car.boosting ? .76 : .32;
                core.scale.y = flameLength*.64;
                core.position.z = -flameLength*.32;
                core.visible = litTier;
                halo.visible = litTier;
                halo.material.opacity = car.boosting ? .66 : .23;
                halo.scale.setScalar(car.boosting ? 1.4 : .66);
            }
        }
        engineSpill.visible = litTier;
        engineSpill.intensity = race.player.boosting ? 9 : 3;
        for (const [i, lamp] of lights.entries()) {
            const lit = state !== "countdown" || i < 4-countdown;
            lamp.emissive.set(state === "countdown" ? "#ff761f" : "#5ff6dc");
            lamp.emissiveIntensity = lit ? 3.9 : .07;
        }
        const car = race.player;
        const p = sampleTrack(car.s);
        course.update(car,dt,{enabled:active,reduced,quality});
        const landingWeight=active&&!reduced ? course.landingWeight() : 0;
        sparks.update(car,p,dt,litTier && state==="race" && !car.finished && !reduced);
        // Retain the existing edge-only speed reference on Low without enabling postprocessing.
        speedFX.update(car,state==="race" && !car.finished && !reduced,litTier ? 1 : .6);
        const shadowCentre = sun.target.position.set(p.x+p.tx*9,p.y+p.ty*9,p.z+p.tz*9);
        shadowCentre.addScaledVector(shadowRight,shadowSnap(shadowCentre.dot(shadowRight),78));
        shadowCentre.addScaledVector(shadowUp,shadowSnap(shadowCentre.dot(shadowUp),72));
        sun.position.copy(sun.target.position).add(sunRay);
        service.update(car.s,litTier);
        const pos = rigs[0].node.position;
        const move = reduced ? 0 : Math.sin(time*.37);
        const speedWeight = reduced ? 0 : THREE.MathUtils.smoothstep(car.speed, 8, 65);
        const behind = active ? 5.1 + speedWeight*.76 + (narrow ? 1.55 : 0)-landingWeight*.32 : (narrow ? 11.6+move*.3 : 6.35+move*.48);
        const sideways = active ? -.38*car.steer : narrow ? 4.2+move*.25 : 5.64+move*.82;
        const blend = cameraReady ? 1-Math.exp(-dt*(active ? 8.5 : 4)) : 1;
        trackQuaternion(p,0,0,riderOrientation);
        // Smooth the frame as a quaternion. World-up interpolation would collapse at loop top.
        if (!cameraReady) cameraTargetRotation.copy(riderOrientation);
        else cameraTargetRotation.slerp(riderOrientation,1-Math.exp(-dt*14));
        cameraLocalOffset.set(-sideways, active ? 2.12-.25*speedWeight+landingWeight*.24 : 3.07, -behind);
        const garageYaw=Math.atan2(sideways,behind)+Math.atan(.43*Math.tan(61*Math.PI/360)*camera.aspect);
        const menuAcross=narrow ? car.d-sideways*2.8/behind : car.d+sideways-Math.tan(garageYaw)*(behind+2.8);
        cameraLocalAim.set(active ? 0 : -(menuAcross-car.d),active ? .7 : 1.1,
            active ? 9+car.speed*.09 : 2.8);
        desired.copy(cameraLocalOffset).applyQuaternion(cameraTargetRotation);
        aim.copy(cameraLocalAim).applyQuaternion(cameraTargetRotation);
        if (active) {
            const future=sampleTrack(car.s+Math.min(18,9+car.speed*.09));
            const preview=trackPoint(future,car.d*.4,1.05).sub(pos);
            aim.lerp(preview,.32);
            const localS=((car.s%TRACK_LENGTH)+TRACK_LENGTH)%TRACK_LENGTH;
            const approaching=SPACE_RINGS.find(ring=>ring.s-localS>6 && ring.s-localS<42);
            if (approaching) {
                const ringPoint=trackPoint(sampleTrack(approaching.s),approaching.d,approaching.height).sub(pos);
                // A small preview cue reveals the optional gate without steering the rider's view.
                const cueWeight=.13*Math.sin((approaching.s-localS-6)/36*Math.PI);
                aim.lerp(ringPoint,cueWeight);
            }
        }
        cameraOffset.lerp(desired,blend);
        lookOffset.lerp(aim,blend);
        camera.position.copy(pos).add(cameraOffset);
        aim.copy(pos).add(lookOffset);
        up.set(0,1,0).applyQuaternion(cameraTargetRotation);
        cameraRig.position.copy(camera.position);
        cameraRig.up.copy(up);
        cameraRig.lookAt(aim);
        if (!cameraReady) camera.quaternion.copy(cameraRig.quaternion);
        else camera.quaternion.slerp(cameraRig.quaternion,1-Math.exp(-dt*18));
        camera.up.copy(up);
        cameraReady = true;
        const boostFov = reduced || !car.boosting ? 0 : 4;
        camera.fov = THREE.MathUtils.lerp(camera.fov, active ? 65 + speedWeight*14 + boostFov : 61, blend);
        frameEvidence={s:car.s,layer:p.layer,deckGap:p.deckGap,airborne:!!car.airborne,height:car.height ?? 0,
            bikePosition:pos.toArray(),bikeQuaternion:rigs[0].node.quaternion.toArray(),
            trackTangent:[p.tx,p.ty,p.tz],trackUp:[p.ux,p.uy,p.uz],
            cameraPosition:camera.position.toArray(),cameraQuaternion:camera.quaternion.toArray(),cameraUp:camera.up.toArray()};
        camera.updateProjectionMatrix();
        const speedEffects = litTier && state==="race" && !car.finished && !reduced;
        orbit.update(camera,time,reduced,speedEffects ? car.speed : 0,car.boosting,canvas.height);
        exhaust.update({thrusters:rigs[0].thrusters,camera,seconds:race.time,speed:car.speed,
            boosting:car.boosting,enabled:speedEffects});
        renderer.info.reset();
        if (gradeActive) cameraGrade.render(time,reduced);
        else renderer.render(scene, camera);
    }
    return { render, selectBike, bikeEvidence:()=>({...selection,modules:selection.modules.map(module=>({...module})),geometryCache:sources.size,playerModel:rigs[0].model.name}), info: renderer.info, shadowMapEnabled: () => sun.castShadow,
        courseEvidence: () => ({...course.read(camera),atmosphere:{id:COURSE_ID,scenery:scenery.read?.(),fog:scene.fog.color.getHexString(),sky:scene.background.getHexString()},frame:frameEvidence}),
        raceEffects: () => ({ grade: gradeActive, runwayPools: pools?.visible ? pools.count : 0,
            speedStreaks: speedFX.read(), ...(gradeActive ? cameraGrade.read() : {ssao:false,bloom:false,depth:false}), fov: camera.fov }),
        setQaOcclusion: (enabled) => cameraGrade?.setOcclusion(enabled),
        setQaShadowLayer(layer) {
            qaShadowLayer=layer;
            for (const rig of rigs) for (const {part,caster} of rig.shell) {
                part.castShadow = caster && layer !== "scenery" && layer !== "scenery-deck";
                part.receiveShadow = layer !== "deck" && layer !== "scenery-deck";
            }
        },
        shadowEvidence: () => ({ mapSize:sun.castShadow ? shadowSize : 0,
            riders:rigs.filter(rig=>rig.node.visible).map(rig=>({
                casters:rig.shell.filter(({part})=>part.castShadow).length,
                receivers:rig.shell.filter(({part})=>part.receiveShadow).length,
                contact:rig.contact.visible,
            })) }),
        setCinema: (values) => cameraGrade?.configure(values),
        habitatEvidence: () => habitat.read(camera),
        orbitEvidence: orbit.read,
        serviceLightingEvidence: service.read,
        flightEvidence: exhaust.read,
        ghostEvidence: () => personalGhost.read(camera),
        instrumentEvidence: () => ({...instrument.read(camera),
            lightingTrial:{enabled:trial,firstBay:frames[0],hemisphere:hemisphere.intensity,
                environment:scene.environmentIntensity},
            attachedToPlayer:instrument.model.parent===rigs[0].node,
            headlamps:headlamps.map(lamp=>({name:lamp.name,enabled:lamp.visible,intensity:lamp.intensity,shadows:lamp.castShadow})),
            sparks:sparks.read(),
            decodedAlbedo:{deck:!!deckAlbedo,ceramic:!!ceramicAlbedo},deckResponse:!!deckResponse,bakedLighting}),
        landmarkInFrame() {
            return landmark.read(camera);
        }, riderInFrame() {
        const p = rigs[0].node.position.clone().project(camera);
        return {x:p.x,y:p.y,visible:Math.abs(p.x)<1 && Math.abs(p.y)<1 && p.z>-1 && p.z<1};
    } };
}
