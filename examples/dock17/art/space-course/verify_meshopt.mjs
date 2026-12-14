import { readFile, writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { MeshoptDecoder } from 'three/examples/jsm/libs/meshopt_decoder.module.js';

const loader = new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const load = async (name) => {
  const raw = await readFile(new URL(name, import.meta.url));
  return {raw, gltf: await loader.parseAsync(raw.buffer.slice(raw.byteOffset, raw.byteOffset + raw.byteLength), '')};
};
const signature = ({gltf}) => {
  const meshes = [];
  gltf.scene.updateMatrixWorld(true);
  gltf.scene.traverse(ob => {
    if (!ob.isMesh) return;
    const position = ob.geometry.attributes.position;
    const index = ob.geometry.index;
    const point = i => [position.getX(i), position.getY(i), position.getZ(i)].map(x=>Object.is(x,-0)?0:x).join(',');
    const triangles = [];
    for (let i=0;i<index.count;i+=3) triangles.push([point(index.getX(i)), point(index.getX(i+1)), point(index.getX(i+2))].sort().join('|'));
    meshes.push({name:ob.name,material:ob.material.name,triangles:triangles.sort()});
  });
  return meshes.sort((a,b)=>a.material.localeCompare(b.material));
};
const original = await load('jump-ring.glb');
const packed = await load('jump-ring-meshopt.glb');
const a=signature(original), b=signature(packed);
if (a.length!==5 || b.length!==5) throw new Error('Expected five material batches');
for(let i=0;i<a.length;i++) {
  if(a[i].material!==b[i].material || JSON.stringify(a[i].triangles)!==JSON.stringify(b[i].triangles)) throw new Error('Decoded triangle mismatch '+a[i].material);
}
const receipt={tool:'gltfpack@1.3.0',arguments:['-cc','-kn','-km','-noq'],sourceBytes:original.raw.length,packedBytes:packed.raw.length,
  packedSha256:createHash('sha256').update(packed.raw).digest('hex'),
  exactDecodedTriangles:true,quantization:false,meshBatches:b.map(x=>({name:x.name,material:x.material,triangles:x.triangles.length})),
  runtimeDecoder:'three@0.187.0 GLTFLoader + bundled MeshoptDecoder',browserRendered:'separate course_render evidence required'};
await writeFile(new URL('meshopt-readback.json',import.meta.url),JSON.stringify(receipt,null,2)+'\n');
console.log(JSON.stringify(receipt,null,2));
