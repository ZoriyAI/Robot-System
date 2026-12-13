import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { MeshoptDecoder } from "three/addons/libs/meshopt_decoder.module.js";
import { createScenery } from "./scenery.mjs";
import { sampleTrack, TRACK_LENGTH, TURN_ENTRIES } from "./simulation.mjs";
import { ROAD_PADS } from "./road-features.mjs";
import bikeFile from "../models/iskra-01.glb";
import gateFile from "../models/dock-17-start.glb";
import boostPadFile from "../models/boost_pad.glb";
import coolingPadFile from "../models/repair_pad.glb";
import beaconFile from "../models/braking_beacon.glb";

const vec = (x, y, z) => new THREE.Vector3(x, y, z);
const color = (hex) => new THREE.Color(hex);
const clamp = THREE.MathUtils.clamp;
const angle = (point) => Math.atan2(point.tx, point.tz);

function trackPoint(point, across, rise) {
    return vec(point.x + point.nx * across, point.y + across * Math.tan(point.bank) + rise,
        point.z + point.nz * across);
}

function cornerBoards(beacon) {
    const group = new THREE.Group();
    const entries = TURN_ENTRIES.flatMap(entry => [112, 56].map(distance => sampleTrack(entry-distance)));
    beacon.updateMatrixWorld(true);
    beacon.traverse(part => {
        if (!part.isMesh) return;
        const instances = new THREE.InstancedMesh(part.geometry, part.material, entries.length);
        const mount = new THREE.Object3D();
        for (const [index, entry] of entries.entries()) {
            mount.position.copy(trackPoint(entry, entry.halfWidth + .86, .01));
            mount.rotation.y = angle(entry);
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
        const point = sampleTrack(pad.s);
        node.position.copy(trackPoint(point, pad.d, .021));
        node.rotation.y = angle(point);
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
    ink.fillStyle = "#a1adb3";
    ink.fillRect(0,0,256,3);
    for (const x of [43, 128, 212]) ink.fillRect(x, 0, 1, 256);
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
    const map = new THREE.CanvasTexture(tile);
    map.wrapT = THREE.RepeatWrapping;
    map.colorSpace = THREE.SRGBColorSpace;
    map.anisotropy = 4;
    return map;
}

function hoverContactMap() {
    const tile = document.createElement("canvas");
    tile.width = tile.height = 64;
    const ink = tile.getContext("2d");
    const fade = ink.createRadialGradient(32,32,3,32,32,30);
    fade.addColorStop(0,"#07101999");
    fade.addColorStop(.55,"#07101955");
    fade.addColorStop(1,"#07101900");
    ink.fillStyle = fade;
    ink.fillRect(0,0,64,64);
    const map = new THREE.CanvasTexture(tile);
    map.colorSpace = THREE.SRGBColorSpace;
    return map;
}

function road() {
    const stations = Math.ceil(TRACK_LENGTH / 2.5);
    const points = Array.from({ length: stations + 1 }, (_, i) => sampleTrack(i * TRACK_LENGTH / stations));
    const track = new THREE.Group();
    const plating = surfaceMap();
    function ribbon(from, to, height, tint, glow = false, map = null) {
        const positions = [], colors = [], indices = [], uv = [];
        for (const [i, point] of points.entries()) {
            const light = 1 + Math.sin(i * 2.71) * .047;
            const surface = color(tint).multiplyScalar(glow ? 1 : light);
            for (const offset of [from(point), to(point)]) {
                positions.push(...trackPoint(point, offset, height).toArray());
                colors.push(surface.r, surface.g, surface.b);
            }
            const repeat = i / stations * Math.round(TRACK_LENGTH / 11.5);
            uv.push(0, repeat, 1, repeat);
            if (i < stations) indices.push(2*i, 2*i+1, 2*i+2, 2*i+2, 2*i+1, 2*i+3);
        }
        const geometry = new THREE.BufferGeometry();
        geometry.setAttribute("position", new THREE.Float32BufferAttribute(positions, 3));
        geometry.setAttribute("color", new THREE.Float32BufferAttribute(colors, 3));
        geometry.setAttribute("uv", new THREE.Float32BufferAttribute(uv, 2));
        geometry.setIndex(indices);
        geometry.computeVertexNormals();
        const material = glow ? new THREE.MeshBasicMaterial({ vertexColors: true }) :
            new THREE.MeshStandardMaterial({ vertexColors: true, roughness: .73, metalness: .36, map });
        track.add(new THREE.Mesh(geometry, material));
    }
    ribbon((p) => -p.halfWidth, (p) => p.halfWidth, 0, "#304552", false, plating);
    ribbon((p) => -p.halfWidth - .34, (p) => -p.halfWidth + .57, .065, "#516572");
    ribbon((p) => p.halfWidth - .57, (p) => p.halfWidth + .34, .065, "#516572");
    ribbon((p) => -p.halfWidth - .16, (p) => -p.halfWidth + .02, .087, "#4be0ff", true);
    ribbon((p) => p.halfWidth - .02, (p) => p.halfWidth + .16, .087, "#ff9c55", true);
    ribbon((p) => -p.halfWidth - .42, (p) => -p.halfWidth - .16, -.70, "#192a39");
    ribbon((p) => p.halfWidth + .16, (p) => p.halfWidth + .42, -.70, "#192a39");

    const marks = [];
    for (let s = 10; s < TRACK_LENGTH; s += 10) {
        const p = sampleTrack(s);
        for (const offset of [-p.halfWidth + .98, p.halfWidth - .98]) marks.push([p, offset, .09, .36, 1.6, "#7a9eaa"]);
        if (p.curvature) marks.push([p, -p.halfWidth + 1.65, .03, .35, 1.6, "#ffb56d"]);
        if (s % 20 === 0) marks.push([p, 0, .014, .07, 2.8, "#648390"]);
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
        new THREE.MeshBasicMaterial({ color: "#fff" }), marks.length);
    const mark = new THREE.Object3D();
    for (const [i, [p, d, y, wide, long, tint]] of marks.entries()) {
        mark.position.copy(trackPoint(p, d, y));
        mark.rotation.set(0, angle(p), p.bank, "YXZ");
        mark.scale.set(wide, 1, long);
        mark.updateMatrix();
        laneMarks.setMatrixAt(i, mark.matrix);
        laneMarks.setColorAt(i, color(tint));
    }
    track.add(laneMarks);
    return track;
}

function orbit() {
    const layer = new THREE.Group();
    const dots = [], hues = [];
    let seed = 193;
    const random = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 2 ** 32;
    for (let i = 0; i < 1460; i++) {
        const z = random() * 2 - 1;
        const theta = random() * Math.PI * 2;
        const radial = Math.sqrt(1-z*z);
        dots.push(1450 * radial * Math.cos(theta), 1450 * z, 1450 * radial * Math.sin(theta));
        const intensity = Math.pow(random(), 1.7) * .6 + .22;
        hues.push(intensity * .68, intensity * .85, intensity);
    }
    const starField = new THREE.BufferGeometry();
    starField.setAttribute("position", new THREE.Float32BufferAttribute(dots, 3));
    starField.setAttribute("color", new THREE.Float32BufferAttribute(hues, 3));
    layer.add(new THREE.Points(starField, new THREE.PointsMaterial({
        size: 2.3, vertexColors: true, fog: false, sizeAttenuation: true, toneMapped: false,
    })));
    const planet = new THREE.Mesh(new THREE.SphereGeometry(620, 56, 36), new THREE.ShaderMaterial({
        vertexShader: `varying vec3 p; varying vec3 n; varying vec3 v;
        void main() { p = normalize(position); n = normalize(normalMatrix * normal);
        vec4 eye = modelViewMatrix * vec4(position,1.); v = -eye.xyz; gl_Position = projectionMatrix * eye; }`,
        fragmentShader: `varying vec3 p; varying vec3 n; varying vec3 v;
        float hash(vec3 x) { return fract(sin(dot(x,vec3(27.13,83.31,144.35)))*42331.77); }
        float noise(vec3 x) { vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f);
          return mix(mix(mix(hash(i),hash(i+vec3(1,0,0)),f.x),mix(hash(i+vec3(0,1,0)),hash(i+vec3(1,1,0)),f.x),f.y),
          mix(mix(hash(i+vec3(0,0,1)),hash(i+vec3(1,0,1)),f.x),mix(hash(i+vec3(0,1,1)),hash(i+vec3(1,1,1)),f.x),f.y),f.z); }
        void main() { float sheet=noise(p*5.)*.56 + noise(p*13.)*.29 + noise(p*36.)*.15;
           float land=smoothstep(.44,.65,sheet);
           float clouds=smoothstep(.49,.68,noise(p*vec3(15.,40.,13.))*.69+noise(p*44.)*.31);
           float sunlight=smoothstep(-.19,.80,dot(p,normalize(vec3(-.28,.62,.52))));
           float limb=pow(1.-max(dot(normalize(n),normalize(v)),0.),4.4);
           vec3 base=mix(vec3(.025,.096,.185),vec3(.097,.23,.28),land);
           vec3 rgb=mix(base,vec3(.53,.74,.80),clouds*.64)*(.22+sunlight*.78);
           gl_FragColor=vec4(rgb+vec3(.16,.42,.68)*limb*(.48+sunlight*.52),1.); }`,
    }));
    planet.position.set(520, -697, -720);
    layer.add(planet);
    return layer;
}

function jet(tint, origin) {
    const group = new THREE.Group();
    group.position.copy(origin);
    const flame = new THREE.Mesh(new THREE.ConeGeometry(.095, 1, 10, 1, true),
        new THREE.MeshBasicMaterial({ color: tint, transparent: true, opacity: .5, side: THREE.DoubleSide,
            blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false }));
    flame.rotation.x = -Math.PI / 2;
    group.add(flame);
    return { group, flame };
}

export async function createVisual(canvas) {
    const renderer = new THREE.WebGLRenderer({ antialias: true, canvas, powerPreference: "high-performance" });
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.21;
    const camera = new THREE.PerspectiveCamera(70, 1, .065, 2800);
    const scene = new THREE.Scene();
    scene.background = color("#060f1a");
    scene.fog = new THREE.FogExp2("#091624", .0030);
    scene.add(orbit(), road());
    const scenery = createScenery({ sampleTrack, length: TRACK_LENGTH });
    scene.add(scenery.group);
    const hemisphere = new THREE.HemisphereLight("#b7ddff", "#2f353a", 1.75);
    const sun = new THREE.DirectionalLight("#ffdaba", 2.04);
    sun.position.set(-65, 80, -20);
    const bounce = new THREE.DirectionalLight("#78c8ff", .75);
    bounce.position.set(60, 28, 120);
    scene.add(hemisphere, sun, bounce);
    const studio = new RoomEnvironment();
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(studio, .08).texture;
    scene.environmentIntensity = .65;
    studio.dispose();
    pmrem.dispose();

    const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
    const [bike, gate, boost, cooling, beacon] = await Promise.all(
        [bikeFile,gateFile,boostPadFile,coolingPadFile,beaconFile].map(url => loader.loadAsync(url)),
    );
    scene.add(placePads({boost,cooling}), cornerBoards(beacon.scene));
    const start = sampleTrack(0);
    gate.scene.rotation.y = angle(start);
    gate.scene.position.copy(trackPoint(start, 0, 0));
    scene.add(gate.scene);
    const lights = [];
    for (let i = 1; i <= 4; i++) {
        const light = gate.scene.getObjectByName("start_signal_" + i);
        light.material = light.material.clone();
        lights.push(light.material);
    }
    bike.scene.updateMatrixWorld(true);
    const mounts = ["socket_thruster_L","socket_thruster_R"].map((socket) =>
        bike.scene.getObjectByName(socket).getWorldPosition(vec(0,0,0)));
    const colors = ["#71e9ff","#ff7e71","#ffe177","#cfa8ff"];
    const contactMap = hoverContactMap();
    const contactGeo = new THREE.PlaneGeometry(3.0,6.05).rotateX(-Math.PI/2);
    const contactMat = new THREE.MeshBasicMaterial({
        map: contactMap, transparent: true, opacity: .84, depthWrite: false, toneMapped: false,
    });
    const rigs = colors.map((tint, i) => {
        const node = new THREE.Group();
        const model = bike.scene.clone(true);
        if (i) model.traverse((part) => {
            if (!part.isMesh || !part.name.includes("Blue")) return;
            part.material = part.material.clone();
            part.material.color.lerp(color(tint), .39).multiplyScalar(.69);
        });
        node.add(model);
        const thrusters = mounts.map((origin) => jet(tint, origin));
        for (const { group } of thrusters) node.add(group);
        const contact = new THREE.Mesh(contactGeo, contactMat);
        scene.add(node, contact);
        return { node, thrusters, contact };
    });

    let cameraReady = false, narrow = false, viewportKey = "";
    const aim = vec(0,0,0);
    function resize(quality) {
        const width = canvas.clientWidth, height = canvas.clientHeight;
        const ratio = Math.min(devicePixelRatio, quality === "low" ? 1 : 1.5);
        const key = width + ":" + height + ":" + ratio;
        if (key === viewportKey || height === 0) return;
        viewportKey = key;
        renderer.setPixelRatio(ratio);
        renderer.setSize(width, height, false);
        camera.aspect = width / height;
        narrow = camera.aspect < 1;
        camera.updateProjectionMatrix();
    }

    function render(race, { time, dt, state, countdown, reduced, quality }) {
        resize(quality);
        const active = state === "race" || state === "countdown";
        scenery.update(time);
        for (const [i, rig] of rigs.entries()) {
            const car = race.cars[i];
            rig.node.visible = rig.contact.visible = !!car;
            if (!car) continue;
            const p = sampleTrack(car.s);
            const location = trackPoint(p, car.d, .30 + Math.sin(time*7+i) * .027);
            if (car.s < .01) location.addScaledVector(vec(p.tx,0,p.tz), -car.grid);
            rig.node.position.copy(location);
            rig.node.rotation.set(0, angle(p)-car.heading, p.bank+car.roll, "YXZ");
            rig.contact.position.set(location.x, p.y + car.d*Math.tan(p.bank) + .037, location.z);
            rig.contact.rotation.set(0, angle(p)-car.heading, -p.bank, "YXZ");
            const flameLength = (car.boosting ? 2.65 : .62) * (1+.10*Math.sin(time*24+i));
            for (const { flame } of rig.thrusters) {
                flame.scale.y = flameLength;
                flame.position.z = -flameLength/2;
                flame.material.opacity = car.boosting ? .76 : .32;
            }
        }
        for (const [i, lamp] of lights.entries()) {
            const lit = state !== "countdown" || i < 4-countdown;
            lamp.emissive.set(state === "countdown" ? "#ff761f" : "#5ff6dc");
            lamp.emissiveIntensity = lit ? 3.9 : .07;
        }
        const car = race.player;
        const p = sampleTrack(car.s);
        const pos = rigs[0].node.position;
        const move = reduced ? 0 : Math.sin(time*.37);
        const behind = active ? 5.2 + car.speed*.048 + (narrow ? 1.6 : 0) : 6.35 + move*.48;
        const sideways = active ? -.35*car.steer : 5.64 + move*.82;
        const desired = pos.clone().addScaledVector(vec(p.tx,0,p.tz), -behind)
            .addScaledVector(vec(p.nx,0,p.nz), sideways);
        desired.y += active ? 2.38 + car.speed*.012 : 3.07;
        const lead = sampleTrack(car.s + (active ? 20 + car.speed*.14 : 2.8));
        const menuAcross = narrow ? car.d - 1.1 : car.d - 4.1;
        const target = trackPoint(lead, active ? car.d*.37 : menuAcross, active ? 1.25 : 1.1);
        const blend = cameraReady ? 1-Math.exp(-dt*(active ? 8.5 : 4)) : 1;
        camera.position.lerp(desired, blend);
        aim.lerp(target, blend);
        cameraReady = true;
        camera.fov = THREE.MathUtils.lerp(camera.fov, active ? 68 + (reduced ? 0 : car.speed*.20) : 61, blend);
        camera.up.set(0,1,0);
        camera.lookAt(aim);
        camera.updateProjectionMatrix();
        renderer.render(scene, camera);
    }
    return { render, info: renderer.info };
}
