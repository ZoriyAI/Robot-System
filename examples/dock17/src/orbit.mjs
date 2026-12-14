import * as THREE from "three";

function starLayers(sky) {
    let seed = 193;
    const random = () => (seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0) / 2 ** 32;
    const types = [
        { count: 1300, size: 4.7, intensity: .48 },
        { count: 360, size: 8.2, intensity: .75 },
        { count: 80, size: 14.8, intensity: .98 },
    ];
    const shades = [[.72,.84,1],[.96,.98,1],[1,.88,.70],[1,.65,.49]];
    const positions = [], tints = [], sizes = [];
    for (const { count, size, intensity } of types) {
        for (let i = 0; i < count; i++) {
            const up = random() * 2 - 1, azimuth = random() * 2 * Math.PI;
            const radial = Math.sqrt(1 - up * up), radius = 1710;
            positions.push(radius * radial * Math.cos(azimuth), radius * up, radius * radial * Math.sin(azimuth));
            const shade = shades[Math.floor(random() * shades.length)];
            const value = intensity * (.27 + .73 * random() ** 2);
            tints.push(shade[0] * value, shade[1] * value, shade[2] * value);
            sizes.push(size);
        }
    }
    const points = new THREE.BufferGeometry();
    points.setAttribute("position", new THREE.Float32BufferAttribute(positions,3));
    points.setAttribute("starTint", new THREE.Float32BufferAttribute(tints,3));
    points.setAttribute("starSize", new THREE.Float32BufferAttribute(sizes,1));
    const uniforms={ viewportHeight:{value:390}, aspect:{value:2}, trail:{value:0} };
    const material=new THREE.ShaderMaterial({
        uniforms, transparent:true, blending:THREE.AdditiveBlending, depthWrite:false, toneMapped:false,
        vertexShader: /* glsl */`
            attribute float starSize;
            attribute vec3 starTint;
            uniform float viewportHeight, aspect, trail;
            varying vec2 direction;
            varying vec3 tint;
            varying float stretch;
            void main(){
                vec4 eye=modelViewMatrix*vec4(position,1.0);
                vec4 clip=projectionMatrix*eye;
                vec2 projected=clip.xy/max(.01,clip.w)*vec2(aspect,1.0);
                float distanceFromCenter=length(projected);
                direction=distanceFromCenter>.001 ? normalize(vec2(projected.x,-projected.y)) : vec2(1.0,0.0);
                stretch=trail*smoothstep(.47,1.25,distanceFromCenter);
                tint=starTint;
                gl_PointSize=clamp(starSize*viewportHeight*.5/max(1.0,-eye.z),1.45,3.9)*(1.0+3.1*stretch);
                gl_Position=clip;
            }
        `,
        fragmentShader: /* glsl */`
            varying vec2 direction;
            varying vec3 tint;
            varying float stretch;
            void main(){
                vec2 point=gl_PointCoord*2.0-1.0;
                vec2 ellipse=vec2(dot(point,direction),dot(point,vec2(-direction.y,direction.x))*(1.0+3.1*stretch));
                float glow=1.0-smoothstep(.05,1.0,length(ellipse));
                gl_FragColor=vec4(tint,glow/(1.0+.65*stretch));
                #include <colorspace_fragment>
            }
        `,
    });
    sky.add(new THREE.Points(points,material));
    return {count:sizes.length,uniforms};
}

const surfaceVertex = /* glsl */`
    varying vec3 surfacePoint, worldPoint, worldNormal;
    void main() {
        surfacePoint = normalize(position);
        worldNormal = normalize(mat3(modelMatrix) * normal);
        vec4 world = modelMatrix * vec4(position, 1.0);
        worldPoint = world.xyz;
        gl_Position = projectionMatrix * viewMatrix * world;
    }
`;

const surfaceFragment = /* glsl */`
    uniform vec3 sun;
    uniform float cloudTime;
    varying vec3 surfacePoint, worldPoint, worldNormal;
    float cell(vec3 q) {
        return fract(sin(dot(q, vec3(27.13, 83.31, 144.35))) * 42331.77);
    }
    float cloudNoise(vec3 q) {
        vec3 i = floor(q), f = fract(q);
        f = f*f*(3.0 - 2.0*f);
        return mix(mix(mix(cell(i),cell(i+vec3(1,0,0)),f.x),mix(cell(i+vec3(0,1,0)),cell(i+vec3(1,1,0)),f.x),f.y),
               mix(mix(cell(i+vec3(0,0,1)),cell(i+vec3(1,0,1)),f.x),mix(cell(i+vec3(0,1,1)),cell(i+vec3(1,1,1)),f.x),f.y),f.z);
    }
    void main() {
        vec3 p = normalize(surfacePoint);
        vec3 n = normalize(worldNormal);
        vec3 toEye = normalize(cameraPosition - worldPoint);
        float daylight = dot(n,sun);
        float lit = smoothstep(-.13,.27,daylight);
        float terrain = cloudNoise(p*5.25)*.59 + cloudNoise(p*14.5)*.27 + cloudNoise(p*38.0)*.14;
        float land = smoothstep(.46,.64,terrain);

        float cs = cos(cloudTime), sn = sin(cloudTime);
        vec3 flow = vec3(cs*p.x-sn*p.z,p.y,sn*p.x+cs*p.z);
        float vapour = cloudNoise(flow*vec3(13.,31.,13.))*.72 + cloudNoise(flow*37.)*.28;
        float clouds = smoothstep(.45,.71,vapour);
        float ice = smoothstep(.78,.99,abs(p.y));
        vec3 sea = mix(vec3(.013,.052,.121),vec3(.026,.114,.178),smoothstep(.22,.55,terrain));
        vec3 landTint = mix(vec3(.055,.132,.127),vec3(.20,.154,.10),smoothstep(.54,.70,terrain));
        vec3 ground = mix(sea,landTint,land);
        ground = mix(ground,vec3(.40,.59,.68),ice*.76);
        float waterShine = pow(max(dot(n,normalize(sun+toEye)),0.0),84.0) * (1.0-land) * (1.0-clouds);
        vec3 daytime = mix(ground,vec3(.61,.75,.87),clouds*.74) *
            (.54+1.32*max(daylight,0.0)) + waterShine*vec3(.48,.56,.57);

        float coast = smoothstep(.45,.50,terrain)*(1.0-smoothstep(.56,.66,terrain));
        float communities = smoothstep(.64,.83,cloudNoise(p*91.))*smoothstep(.70,.96,cloudNoise(p*178.));
        vec3 night = ground*.092 + coast*communities*(1.0-clouds*.91)*vec3(2.05,.66,.17);
        float limb = pow(1.0-max(dot(n,toEye),0.0),3.6);
        float twilight = smoothstep(-.24,.60,daylight);
        vec3 air = limb*mix(vec3(.018,.058,.13),vec3(.12,.40,.75),twilight);
        gl_FragColor = vec4(mix(night,daytime,lit) + air,1.0);
        #include <tonemapping_fragment>
        #include <colorspace_fragment>
    }
`;

function makePlanet(sun) {
    const radius = 373;
    const surface = new THREE.ShaderMaterial({
        uniforms:{ sun:{value:sun}, cloudTime:{value:0} },
        vertexShader:surfaceVertex, fragmentShader:surfaceFragment,
    });
    const planet = new THREE.Mesh(new THREE.SphereGeometry(radius, 56, 36), surface);
    planet.name = "Ardent, the inhabited planet below the shipyard";
    planet.position.set(1210, 90, -665);
    const shell = new THREE.Mesh(new THREE.SphereGeometry(radius*1.046, 40, 28), new THREE.ShaderMaterial({
        uniforms:{ sun:{value:sun} }, vertexShader:surfaceVertex, toneMapped:false,
        transparent:true, depthWrite:false, side:THREE.BackSide, blending:THREE.AdditiveBlending,
        fragmentShader: /* glsl */`
            uniform vec3 sun;
            varying vec3 worldPoint, worldNormal;
            void main() {
                vec3 n=normalize(worldNormal);
                vec3 viewDir=normalize(cameraPosition-worldPoint);
                float limb=pow(max(0.0,1.0-abs(dot(n,viewDir))),3.1);
                float lit=smoothstep(-.25,.5,dot(n,sun));
                gl_FragColor=vec4(mix(vec3(.04,.13,.28),vec3(.20,.48,.85),lit),limb*(.08+.19*lit));
                #include <colorspace_fragment>
            }
        `,
    }));
    planet.add(shell);
    return {planet, surface};
}

export function createOrbit(nebulaMap, lightDirection) {
    const group = new THREE.Group(), sky = new THREE.Group();
    const stars = starLayers(sky);
    const clouds = [];
    if (nebulaMap) {
        for (const [position, size, tint, opacity] of [
            [[880, 335, -110], [1160, 480], "#a5cbff", .57],
            [[925, 270, 460], [1430, 590], "#c8a9ef", .42],
            [[-300, 300, 930], [1110, 488], "#94bddc", .32],
        ]) {
            const card = new THREE.Sprite(new THREE.SpriteMaterial({map:nebulaMap,color:tint,opacity,
                fog:false,transparent:true,depthWrite:false,blending:THREE.AdditiveBlending,toneMapped:false}));
            card.position.set(...position);
            card.scale.set(size[0],size[1],1);
            card.renderOrder = -10;
            sky.add(card);
            clouds.push(card);
        }
    }
    const {planet, surface} = makePlanet(lightDirection);
    group.add(sky,planet);
    return {
        group,
        update(camera, time, reduced, speed, boosting, viewportHeight) {
            sky.position.copy(camera.position);
            stars.uniforms.viewportHeight.value=viewportHeight;
            stars.uniforms.aspect.value=camera.aspect;
            const travel=THREE.MathUtils.smoothstep(speed,35,69);
            stars.uniforms.trail.value=reduced ? 0 : Math.min(1,travel*(boosting ? 1.3 : .62));
            surface.uniforms.cloudTime.value = reduced ? 0 : time*.004;
            planet.rotation.y = .43 + (reduced ? 0 : time*.0018);
            for (const [i, card] of clouds.entries()) {
                card.material.rotation = (i-1)*.15 + (reduced ? 0 : Math.sin(time*.06+i)*.018);
            }
        },
        read: () => ({ starCount:stars.count, starStretch:stars.uniforms.trail.value, nebulaLayers:clouds.length,
            cloudAngle:surface.uniforms.cloudTime.value, planetAngle:planet.rotation.y, atmosphere:true }),
    };
}
