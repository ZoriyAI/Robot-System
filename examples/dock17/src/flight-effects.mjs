import * as THREE from "three";

export function exhaustWake() {
    const limit=22, samplePeriod=1/55;
    const traces=[[],[]];
    const geometry=new THREE.BufferGeometry();
    const positions=new THREE.BufferAttribute(new Float32Array(limit*2*2*3),3).setUsage(THREE.DynamicDrawUsage);
    const colors=new THREE.BufferAttribute(new Float32Array(limit*2*2*3),3).setUsage(THREE.DynamicDrawUsage);
    const indices=[];
    for(let i=0;i<limit*2-1;i++){
        if(i===limit-1)continue;
        const a=2*i;
        indices.push(a,a+1,a+2,a+1,a+3,a+2);
    }
    geometry.setAttribute("position",positions);
    geometry.setAttribute("color",colors);
    geometry.setIndex(indices);
    const wake=new THREE.Mesh(geometry,new THREE.MeshBasicMaterial({vertexColors:true,transparent:true,
        blending:THREE.AdditiveBlending,opacity:.61,depthWrite:false,side:THREE.DoubleSide,fog:false,toneMapped:false}));
    wake.name="Twin thruster exhaust wakes";
    wake.frustumCulled=false;
    wake.visible=false;
    const sample=new THREE.Vector3(), direction=new THREE.Vector3(), toEye=new THREE.Vector3(), lateral=new THREE.Vector3();
    const blue=new THREE.Color("#3bafff"), plasma=new THREE.Color("#92e6ff"), tint=new THREE.Color();
    let lastSample=-Infinity;

    function clear() {
        traces[0].length=0;
        traces[1].length=0;
        lastSample=-Infinity;
        wake.visible=false;
    }

    function update({thrusters,camera,seconds,speed,boosting,enabled}) {
        if(!enabled||speed<12){clear();return;}
        if(seconds<lastSample||seconds-lastSample>.4)clear();
        if(seconds-lastSample>=samplePeriod){
            for(const [i,{group}] of thrusters.entries()){
                group.localToWorld(sample.set(0,0,-.20));
                traces[i].unshift({point:sample.clone(),born:seconds,boosting});
                if(traces[i].length>limit)traces[i].pop();
            }
            lastSample=seconds;
        }
        wake.visible=traces[0].length>=2;
        if(!wake.visible)return;
        for(const [traceId,trace] of traces.entries()){
            const tail=trace.at(-1);
            for(let i=0;i<limit;i++){
                const item=trace[i]??tail, point=item.point;
                const newer=trace[Math.max(i-1,0)]?.point??point;
                const older=trace[i+1]?.point??point;
                direction.subVectors(newer,older);
                toEye.subVectors(camera.position,point);
                lateral.crossVectors(direction,toEye).normalize();
                const age=seconds-item.born;
                const life=item.boosting ? .34 : .115;
                const freshness=Math.max(0,1-age/life);
                const opacity=i<trace.length ? freshness**2.1 : 0;
                const width=(item.boosting ? .073 : .030)*(.43+.57*freshness);
                lateral.multiplyScalar(width);
                tint.copy(item.boosting ? plasma : blue).multiplyScalar(opacity*(item.boosting?.68:.26));
                const vertex=(traceId*limit+i)*2;
                positions.setXYZ(vertex,point.x-lateral.x,point.y-lateral.y,point.z-lateral.z);
                positions.setXYZ(vertex+1,point.x+lateral.x,point.y+lateral.y,point.z+lateral.z);
                colors.setXYZ(vertex,tint.r,tint.g,tint.b);
                colors.setXYZ(vertex+1,tint.r,tint.g,tint.b);
            }
        }
        positions.needsUpdate=true;
        colors.needsUpdate=true;
    }
    return {wake,update,clear,read:()=>({visible:wake.visible,samples:traces[0].length,
        boostSamples:traces[0].filter(sample=>sample.boosting).length})};
}
