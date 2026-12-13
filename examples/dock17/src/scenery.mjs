import * as THREE from 'three';

/** Dock-17: instanced industrial set dressing. Road, sky, and racers belong to the caller. */
export function createScenery({ sampleTrack, length }) {
  const group = new THREE.Group();
  group.name = 'Dock-17 orbital repair yards';
  const probeCount = Math.max(256, Math.ceil(length / 2));
  const road = Array.from({ length: probeCount }, (_, i) => sampleTrack(i * length / probeCount));
  const batches = { steel: [], cyan: [], amber: [], cylinders: [], rings: [], carrier: [], engines: [] };
  const dummy = new THREE.Object3D();
  const graphite = 0x26333f, steel = 0x536572, bronze = 0x987351;
  const box = (key, x, y, z, sx, sy, sz, color = graphite, yaw = 0, roll = 0) => {
    batches[key].push({ x, y, z, sx, sy, sz, color, yaw, roll });
  };
  // Test against the whole closed circuit, not just the local sample: hairpins need clearance too.
  const clear = (x, z, radius = 0) => road.every(p =>
    Math.hypot(x - p.x, z - p.z) > p.halfWidth + radius + 7);
  const beam = (a, b, width = 1.2, color = steel) => {
    const v = new THREE.Vector3().subVectors(b, a);
    const entry = { position: a.clone().add(b).multiplyScalar(.5), quaternion: new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), v.clone().normalize()), scale: new THREE.Vector3(width, v.length(), width), color };
    batches.steel.push(entry);
  };
  const local = (p, offset, ahead = 0) => ({
    x: p.x + p.nx * offset + p.tx * ahead,
    z: p.z + p.nz * offset + p.tz * ahead
  });
  // Close repeated service pylons are recognizably directional through angled cyan fins.
  for (let i = 0; i < 62; i++) {
    const p = sampleTrack(length * (i + .35) / 62);
    const side = i % 2 ? -1 : 1;
    const q = local(p, side * (p.halfWidth + 12));
    if (!clear(q.x, q.z, 4)) continue;
    const yaw = Math.atan2(p.tx, p.tz);
    box('steel', q.x, p.y - 8, q.z, 6, 3, 9, steel, yaw);
    box('steel', q.x, p.y - 1, q.z, 2.2, 15, 2.2, graphite, yaw);
    box('steel', q.x, p.y + 6, q.z, 3.6, 1.5, 5, bronze, yaw);
    box('cyan', q.x + p.nx * side * .2, p.y + 3.5, q.z, .35, 6, .4, 0xffffff, yaw);
    box('cyan', q.x + p.tx * 1.5, p.y + 6.9, q.z + p.tz * 1.5, 3.8, .18, .4, 0xffffff, yaw + .5 * side);
    box('amber', q.x, p.y - 5.9, q.z, 6.2, .22, .45, 0xffffff, yaw);
    // Recessed modular service piers sit beneath the track horizon, never create a road deck.
    if (i % 3 === 0) {
      box('steel', q.x + p.nx * side * 8, p.y - 14, q.z, 15, 4, 18, graphite, yaw);
      for (let rib = -1; rib <= 1; rib++) {
        const r = local(p, side * (p.halfWidth + 20), rib * 5);
        box('steel', r.x, p.y - 11.7, r.z, 13, .7, .7, bronze, yaw);
      }
    }
  }
  // Tall asymmetric truss gantries define the middle distance without crossing the race corridor.
  for (let i = 0; i < 15; i++) {
    const p = sampleTrack(length * (i + .2) / 15);
    const side = i % 2 ? 1 : -1;
    const q = local(p, side * (p.halfWidth + 42));
    if (!clear(q.x, q.z, 17)) continue;
    const yaw = Math.atan2(p.tx, p.tz);
    const y = p.y - 24, height = 48 + (i % 4) * 8;
    const point = (across, up, forward) => new THREE.Vector3(q.x + p.nx * across + p.tx * forward, y + up, q.z + p.nz * across + p.tz * forward);
    box('steel', q.x, y, q.z, 22, 6, 28, graphite, yaw);
    for (const f of [-9, 9]) {
      for (const a of [-7, 7]) beam(point(a, 0, f), point(a, height, f), 1.8, steel);
      for (let tier = 0; tier < 4; tier++) {
        const lo = tier * height / 4, hi = (tier + 1) * height / 4;
        beam(point(-7, lo, f), point(7, hi, f), .8, bronze);
        beam(point(7, lo, f), point(-7, hi, f), .8, bronze);
      }
    }
    // Cantilever extends outward, away from the road; hanging cables remain outside clearance.
    const end = side * 30;
    beam(point(0, height, 0), point(end, height + 5, 0), 3.4, bronze);
    beam(point(0, height - 10, 0), point(end, height + 5, 0), 1.1, steel);
    beam(point(end, height + 5, 0), point(end, height - 17, 0), .25, steel);
    const hook = point(end, height - 17, 0);
    box('amber', hook.x, hook.y, hook.z, 2, 1, 2);
    box('cyan', q.x, y + height + 1, q.z, 13, .4, 2, 0xffffff, yaw);
    // Dockside cargo blocks and their repeating reinforced ribs.
    for (let c = 0; c < 5; c++) {
      const cp = point(side * (15 + c % 2 * 10), 2 + Math.floor(c / 2) * 5, (c % 3 - 1) * 10);
      box('steel', cp.x, cp.y, cp.z, 8, 4.5, 8, c % 2 ? bronze : steel, yaw);
      box('cyan', cp.x, cp.y + 1.2, cp.z, 8.05, .16, 8.05, 0xffffff, yaw);
    }
  }
  // Deep repair assets: open solar wings, segmented hulls, tanks and docking collars.
  for (let i = 0; i < 18; i++) {
    const p = sampleTrack(length * (i + .7) / 18);
    const q = local(p, (i % 2 ? -1 : 1) * (p.halfWidth + 48));
    const y = p.y - 44 - i % 4 * 12;
    const yaw = Math.atan2(p.tx, p.tz) + .35;
    box('steel', q.x, y, q.z, 10, 7, 27, i % 3 ? steel : bronze, yaw);
    box('steel', q.x, y + 4.5, q.z, 6, 3, 12, graphite, yaw);
    for (const wing of [-1, 1]) {
      const wx = q.x + Math.cos(yaw) * wing * 17, wz = q.z - Math.sin(yaw) * wing * 17;
      box('steel', wx, y, wz, 22, .5, 17, 0x172b47, yaw);
      for (let k = -2; k <= 2; k++) box('cyan', wx + Math.sin(yaw) * k * 3, y + .3, wz + Math.cos(yaw) * k * 3, 21, .13, .16, 0xffffff, yaw);
    }
    batches.cylinders.push({ x: q.x, y: y - 5, z: q.z, sx: 4, sy: 16, sz: 4, color: bronze, yaw, roll: Math.PI / 2 });
    batches.rings.push({ x: q.x, y, z: q.z, sx: 8, sy: 8, sz: 8, color: bronze, yaw });
  }
  // One moving logistics carrier, three batches. Motion uses batch group transforms only.
  box('carrier', 0, 0, 0, 9, 3.5, 24, steel);
  box('carrier', 0, 3, -5, 5, 3, 7, graphite);
  for (const x of [-7, 7]) {
    box('carrier', x, -1, 1, 4, 5, 15, bronze);
    box('engines', x, -1, -7, 2.5, 2.5, .6);
  }
  const geometry = new THREE.BoxGeometry(1, 1, 1);
  const opaque = new THREE.MeshStandardMaterial({ color: 0xffffff, metalness: .72, roughness: .47 });
  const cyan = new THREE.MeshBasicMaterial({ color: 0x57e5e9, toneMapped: false });
  const amber = new THREE.MeshBasicMaterial({ color: 0xffb25c, toneMapped: false });
  const flying = new THREE.Group(); flying.name = 'slow logistics carrier'; group.add(flying);
  const specs = [
    ['steel', geometry, opaque], ['cyan', geometry, cyan], ['amber', geometry, amber],
    ['cylinders', new THREE.CylinderGeometry(1, 1, 1, 10), opaque],
    ['rings', new THREE.TorusGeometry(1, .09, 5, 16), opaque],
    ['carrier', geometry, opaque], ['engines', geometry, cyan]
  ];
  for (const [name, geom, material] of specs) {
    const entries = batches[name];
    if (!entries.length) continue;
    const mesh = new THREE.InstancedMesh(geom, material, entries.length);
    mesh.name = `Dock-17 ${name}`;
    entries.forEach((e, index) => {
      if (e.position) {
        dummy.position.copy(e.position); dummy.quaternion.copy(e.quaternion); dummy.scale.copy(e.scale);
      } else {
        dummy.position.set(e.x, e.y, e.z); dummy.rotation.set(0, e.yaw || 0, e.roll || 0); dummy.scale.set(e.sx, e.sy, e.sz);
      }
      dummy.updateMatrix(); mesh.setMatrixAt(index, dummy.matrix);
      if (material === opaque) mesh.setColorAt(index, new THREE.Color(e.color));
    });
    mesh.instanceMatrix.needsUpdate = true;
    if (mesh.instanceColor) mesh.instanceColor.needsUpdate = true;
    mesh.computeBoundingBox(); mesh.computeBoundingSphere();
    (name === 'carrier' || name === 'engines' ? flying : group).add(mesh);
  }
  const update = timeSeconds => {
    const p = sampleTrack((length * .14 + timeSeconds * 3) % length);
    flying.position.set(p.x + p.nx * 64, p.y + 45 + Math.sin(timeSeconds * .15) * 4, p.z + p.nz * 64);
    flying.rotation.y = Math.atan2(p.tx, p.tz);
  };
  update(0);
  group.userData.scenery = { drawBatches: specs.filter(([name]) => batches[name].length).length, instances: Object.fromEntries(Object.entries(batches).map(([key, list]) => [key, list.length])), clearance: 'Whole-loop sampled horizontal clearance for all tall near-field pylons and gantry cores; deep repair assets below the road.' };
  return { group, update };
}
