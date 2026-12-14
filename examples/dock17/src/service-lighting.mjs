import * as THREE from "three";
import { sampleTrack, TRACK_LENGTH } from "./simulation.mjs";
import { trackPoint, trackQuaternion } from "./course-visuals.mjs";

const cues = [
    [16,"#bce9ff"], [173,"#fab16c"], [205,"#8bd7ff"], [236,"#ffb562"],
    [380,"#9cdeff"], [491,"#ffbf7e"], [667,"#f8aa62"], [818,"#82ccff"], [1027,"#ffc38c"],
];
const distanceAround = (a,b) => {
    const delta = Math.abs(a-b);
    return Math.min(delta, TRACK_LENGTH-delta);
};

function portalFloor(texture, fixtures) {
    const positions = [], coordinates = [], colors = [], indices = [];
    for (const { distance, color } of fixtures) {
        const offset = positions.length/3;
        for(let i=0;i<=12;i++){
            const v=i/12, p=sampleTrack(distance+(v-.5)*30);
            const envelope = THREE.MathUtils.smoothstep(v,0,.18)*(1-THREE.MathUtils.smoothstep(v,.82,1));
            for(let j=0;j<=8;j++){
                const u=j/8, across=(u-.5)*2*p.halfWidth*.98;
                const spill = envelope * THREE.MathUtils.smoothstep(u,0,.23)*(1-THREE.MathUtils.smoothstep(u,.77,1));
                positions.push(...trackPoint(p,across,.016).toArray());
                coordinates.push(u,1-v);
                colors.push(color.r*spill,color.g*spill,color.b*spill);
                const k=offset+i*9+j;
                if(i<12&&j<8 && !sampleTrack(distance+((i+.5)/12-.5)*30).deckGap)
                    indices.push(k,k+1,k+9,k+9,k+1,k+10);
            }
        }
    }
    const surface = new THREE.BufferGeometry();
    surface.setAttribute("position",new THREE.Float32BufferAttribute(positions,3));
    surface.setAttribute("uv",new THREE.Float32BufferAttribute(coordinates,2));
    surface.setAttribute("color",new THREE.Float32BufferAttribute(colors,3));
    surface.setIndex(indices);
    const mat=new THREE.MeshBasicMaterial({map:texture,vertexColors:true,transparent:true,opacity:.27,
        blending:THREE.AdditiveBlending,depthWrite:false,fog:false});
    const floor=new THREE.Mesh(surface,mat);
    floor.name="Blender Cycles baked key-light pools";
    return floor;
}

function beamMesh(geometry) {
    const material=new THREE.ShaderMaterial({
        uniforms:{tint:{value:new THREE.Color()},density:{value:0}},
        transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false,
        vertexShader: /* glsl */`
            varying vec3 eyeDirection, viewNormal;
            varying float fromLamp;
            void main() {
                vec4 eye=modelViewMatrix*vec4(position,1.0);
                eyeDirection=-eye.xyz;
                viewNormal=normalMatrix*normal;
                fromLamp=.5-position.y;
                gl_Position=projectionMatrix*eye;
            }
        `,
        fragmentShader: /* glsl */`
            uniform vec3 tint;
            uniform float density;
            varying vec3 eyeDirection, viewNormal;
            varying float fromLamp;
            void main() {
                float profile=smoothstep(.02,.19,fromLamp)*(1.0-smoothstep(.30,1.0,fromLamp));
                float edge=abs(dot(normalize(eyeDirection),normalize(viewNormal)));
                gl_FragColor=vec4(tint,density*profile*smoothstep(.10,.90,edge));
                #include <colorspace_fragment>
            }
        `,
    });
    const beam=new THREE.Mesh(geometry,material);
    beam.visible=false;
    return beam;
}

export function serviceLighting(model, bakedMap) {
    const group=new THREE.Group();
    group.name="Service portals and keyed pools of light";
    model.updateMatrixWorld(true);
    const origin=model.getObjectByName("LightOrigin").getWorldPosition(new THREE.Vector3());
    const aim=model.getObjectByName("LightAim").getWorldPosition(new THREE.Vector3());
    const marker = new THREE.Object3D();
    const fixtures=cues.filter(([distance])=>!sampleTrack(distance).deckGap).map(([distance,tint])=>{
        const point=sampleTrack(distance);
        marker.position.copy(trackPoint(point,0,.025));
        marker.quaternion.copy(trackQuaternion(point));
        marker.updateMatrix();
        const matrix=marker.matrix.clone();
        return {distance,matrix,color:new THREE.Color(tint),origin:origin.clone().applyMatrix4(matrix),
            aim:aim.clone().applyMatrix4(matrix)};
    });
    model.traverse(part=>{
        if(!part.isMesh)return;
        const isEmitter=part.material.emissive?.getHex()!==0;
        const material=isEmitter ? new THREE.MeshBasicMaterial({color:new THREE.Color().setScalar(1.32),toneMapped:false}) : part.material;
        const instances=new THREE.InstancedMesh(part.geometry,material,fixtures.length);
        const placement=new THREE.Matrix4();
        for(const [i,fixture] of fixtures.entries()){
            instances.setMatrixAt(i,placement.multiplyMatrices(fixture.matrix,part.matrixWorld));
            if(isEmitter)instances.setColorAt(i,fixture.color);
        }
        instances.castShadow=!isEmitter;
        instances.receiveShadow=!isEmitter;
        instances.computeBoundingSphere();
        group.add(instances);
    });
    if(bakedMap)group.add(portalFloor(bakedMap,fixtures));

    const channels=Array.from({length:2},()=>new THREE.SpotLight("#ffffff",0,23,.62,.71,2));
    const beamShape=new THREE.ConeGeometry(1,1,24,1,true);
    const beams=channels.map(()=>beamMesh(beamShape));
    group.add(...beams);
    const up=new THREE.Vector3(0,1,0), vector=new THREE.Vector3();
    const active=[null,null];
    for(const light of channels)group.add(light,light.target);
    function update(progress,standard){
        const s=((progress%TRACK_LENGTH)+TRACK_LENGTH)%TRACK_LENGTH;
        const nearest=fixtures.map(fixture=>[distanceAround(fixture.distance,s),fixture]).sort((a,b)=>a[0]-b[0]);
        for(const [index,light] of channels.entries()){
            const [distance,fixture]=nearest[index];
            light.visible=standard&&distance<34;
            light.intensity=light.visible ? 305*(1-THREE.MathUtils.smoothstep(distance,17,34)) : 0;
            light.position.copy(fixture.origin);
            light.target.position.copy(fixture.aim);
            light.color.copy(fixture.color);
            const beam=beams[index];
            beam.visible=light.visible&&light.intensity>20;
            if(beam.visible){
                vector.subVectors(fixture.origin,fixture.aim);
                beam.position.copy(fixture.origin).addScaledVector(vector,-.36);
                beam.scale.set(2.33,vector.length()*.72,2.33);
                beam.quaternion.setFromUnitVectors(up,vector.normalize());
                beam.material.uniforms.tint.value.copy(fixture.color);
                beam.material.uniforms.density.value=light.intensity*.00032;
            }
            active[index]=light.visible ? {station:fixture.distance,intensity:light.intensity,color:light.color.getHexString()} : null;
        }
    }
    return {group,update,read:()=>({portals:fixtures.length,bakedFloor:!!bakedMap,active:active.filter(Boolean),
        serviceBeams:beams.filter(beam=>beam.visible).length})};
}
