import {readFile,writeFile} from 'node:fs/promises';
import {createHash} from 'node:crypto';
import {GLTFLoader} from 'three/examples/jsm/loaders/GLTFLoader.js';
import {MeshoptDecoder} from 'three/examples/jsm/libs/meshopt_decoder.module.js';
import {Box3} from 'three';
const loader=new GLTFLoader().setMeshoptDecoder(MeshoptDecoder);
const names=['vector','manta','upgrade-modules','relay-arch','eclipse-rocks'];
async function load(name){let raw=await readFile(new URL(name,import.meta.url));return{raw,gltf:await loader.parseAsync(raw.buffer.slice(raw.byteOffset,raw.byteOffset+raw.byteLength),'')}}
function shape(gltf){let rows=[];gltf.scene.traverse(o=>{if(!o.isMesh)return;let p=o.geometry.attributes.position,ix=o.geometry.index;let point=i=>[p.getX(i),p.getY(i),p.getZ(i)].map(v=>Object.is(v,-0)?0:v).join(',');let t=[];for(let i=0;i<ix.count;i+=3)t.push([point(ix.getX(i)),point(ix.getX(i+1)),point(ix.getX(i+2))].sort().join('|'));rows.push({name:o.name,material:o.material.name,triangles:t.sort()})});return rows.sort((a,b)=>a.name.localeCompare(b.name))}
const result=[];
for(const name of names){
 const source=await load(name+'-source.glb'),packed=await load(name+'.glb');const a=shape(source.gltf),b=shape(packed.gltf);
 if(JSON.stringify(a)!==JSON.stringify(b))throw Error('Exact triangle/material/node mismatch: '+name);
 const scene=packed.gltf.scene;scene.updateMatrixWorld(true);const bounds=new Box3().setFromObject(scene);
 const report={asset:name,bytes:packed.raw.length,sourceBytes:source.raw.length,sha256:createHash('sha256').update(packed.raw).digest('hex'),
 exactDecodedTriangles:true,meshBatches:b.length,triangles:b.reduce((v,m)=>v+m.triangles.length,0),bounds:{min:bounds.min.toArray(),max:bounds.max.toArray()},materials:[...new Set(b.map(m=>m.material))]};
 if(['vector','manta'].includes(name)){
  if(packed.raw.length>120000)throw Error('Bike exceeds120KB');
  report.sockets={};
  for(const n of ['root_bike','socket_thruster_L','socket_thruster_R']){let o=scene.getObjectByName(n);if(!o)throw Error('Missing '+n);report.sockets[n]=o.position.toArray()}
 }
 if(name==='upgrade-modules')report.groups=['Thruster','Stabilizer','Brake','Capacitor','Cooling'].map(n=>{if(!scene.getObjectByName(n))throw Error('Missing '+n);return n});
 result.push(report);
}
await writeFile(new URL('runtime-readback.json',import.meta.url),JSON.stringify({decoder:'three0.187.0 bundled MeshoptDecoder',quantization:false,assets:result},null,2)+'\n');
console.log(JSON.stringify(result,null,2));
