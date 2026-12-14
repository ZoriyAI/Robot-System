import * as THREE from "three";
import { EffectComposer } from "three/addons/postprocessing/EffectComposer.js";
import { RenderPass } from "three/addons/postprocessing/RenderPass.js";
import { ShaderPass } from "three/addons/postprocessing/ShaderPass.js";
import { SSAOPass } from "three/addons/postprocessing/SSAOPass.js";
import { BokehPass } from "three/addons/postprocessing/BokehPass.js";
import { UnrealBloomPass } from "three/addons/postprocessing/UnrealBloomPass.js";
import { sampleTrack, TRACK_LENGTH } from "./simulation.mjs";
import { trackPoint, trackQuaternion } from "./course-visuals.mjs";

export function runwayPools(texture) {
    const stations = Array.from({length:Math.floor(TRACK_LENGTH/8)},(_,i)=>sampleTrack(4+i*8))
        .filter(point=>!point.deckGap);
    const count = stations.length;
    const surface = new THREE.PlaneGeometry(1, 1).rotateX(-Math.PI / 2);
    const material = new THREE.MeshBasicMaterial({ map: texture, opacity: .36, transparent: true,
        blending: THREE.AdditiveBlending, depthWrite: false, fog: false, toneMapped: false });
    const pools = new THREE.InstancedMesh(surface, material, count * 2);
    pools.name = "Blender-baked light pools";
    const locator = new THREE.Object3D();
    const tints = [new THREE.Color("#5cb9d6"), new THREE.Color("#eda26a")];
    for (let i = 0; i < count; i++) {
        const point = stations[i];
        for (const [j, side] of [-1, 1].entries()) {
            const across = side * (point.halfWidth - .85);
            locator.position.copy(trackPoint(point,across,.082));
            locator.quaternion.copy(trackQuaternion(point));
            locator.scale.set(2.7, 1, 5.1);
            locator.updateMatrix();
            pools.setMatrixAt(i * 2 + j, locator.matrix);
            pools.setColorAt(i * 2 + j, tints[j]);
        }
    }
    return pools;
}

export function makeSpeedStreaks() {
    const count = 16, stride = 8.0;
    const positions = new THREE.BufferAttribute(new Float32Array(count * 6), 3).setUsage(THREE.DynamicDrawUsage);
    const colors = new THREE.BufferAttribute(new Float32Array(count * 6), 3);
    for (let i = 0; i < count; i++) {
        const warm = i % 2 === 1;
        colors.setXYZ(i * 2, 0, 0, 0);
        colors.setXYZ(i * 2 + 1, warm ? .74 : .28, warm ? .37 : .65, warm ? .13 : .80);
    }
    const geometry = new THREE.BufferGeometry();
    geometry.setAttribute("position", positions);
    geometry.setAttribute("color", colors);
    const material = new THREE.LineBasicMaterial({ vertexColors: true, transparent: true,
        blending: THREE.AdditiveBlending, depthWrite: false, toneMapped: false });
    const streaks = new THREE.LineSegments(geometry, material);
    streaks.name = "Peripheral motion streaks";
    streaks.frustumCulled = false;
    streaks.visible = false;

    function update(car, enabled, opacityScale = 1) {
        const strength = enabled ? THREE.MathUtils.smoothstep(car.speed, 20, 59) : 0;
        streaks.visible = strength > .02;
        if (!streaks.visible) return;
        material.opacity = strength * (car.boosting ? .55 : .26) * opacityScale;
        const length = 1.4 + strength * (car.boosting ? 6.2 : 3.6);
        const first = Math.floor(car.s / stride - 1);
        for (let i = 0; i < count; i++) {
            const point = sampleTrack((first + Math.floor(i / 2)) * stride);
            const across = (i % 2 ? 1 : -1) * (point.halfWidth - .61);
            const location=trackPoint(point,across,.32);
            const span=point.deckGap ? 0 : length;
            positions.setXYZ(i * 2, location.x-point.tx*span,location.y-point.ty*span,location.z-point.tz*span);
            positions.setXYZ(i * 2 + 1,location.x,location.y,location.z);
        }
        positions.needsUpdate = true;
    }
    return { streaks, update, read: () => ({ visible: streaks.visible, opacity: streaks.visible ? material.opacity : 0 }) };
}

export function cinematicOutput(renderer, scene, camera) {
    const composer = new EffectComposer(renderer);
    composer.addPass(new RenderPass(scene, camera));
    let occlusion, bloom, depth, reducedGrain = 0;
    let width = 1, height = 1, pixelRatio = renderer.getPixelRatio();
    const output = new ShaderPass({
        uniforms: { tDiffuse:{value:null}, texel:{value:new THREE.Vector2(1,1)}, contrast:{value:.13},
            saturation:{value:1.055}, warmth:{value:0}, vignette:{value:.11}, grain:{value:0},
            phase:{value:0}, softGlow:{value:.049}, threshold:{value:.95} },
        vertexShader: /* glsl */`
            varying vec2 vUv;
            void main() {
                vUv = uv;
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }
        `,
        fragmentShader: /* glsl */`
            uniform sampler2D tDiffuse;
            uniform vec2 texel;
            uniform float contrast, saturation, warmth, vignette, grain, phase, softGlow, threshold;
            varying vec2 vUv;
            const vec3 lumaWeights = vec3(.2126, .7152, .0722);

            vec3 glow(vec2 offset) {
                vec3 light = texture2D(tDiffuse, vUv + offset).rgb;
                return min(light, vec3(4.0)) * smoothstep(threshold, threshold+1.35, dot(light, lumaWeights));
            }

            void main() {
                vec3 sceneColor = texture2D(tDiffuse, vUv).rgb;
                vec2 spread = texel * 3.0;
                vec3 result = sceneColor;
                if (softGlow > 0.0) {
                    vec3 halo = glow(vec2(spread.x, 0.0)) + glow(vec2(-spread.x, 0.0))
                              + glow(vec2(0.0, spread.y)) + glow(vec2(0.0, -spread.y));
                    result += halo * softGlow;
                }
                float luma = dot(result, lumaWeights);
                result = mix(vec3(luma), result, saturation);
                result *= 1.0 + contrast * (luma / (luma + .20) - .49);
                result *= mix(vec3(.965, 1.01, 1.055), vec3(1.018, 1.0, .98), smoothstep(.04, .65, luma));
                result *= vec3(1.0 + warmth, 1.0, 1.0 - warmth);
                result *= 1.0 - vignette * smoothstep(.37, .69, length(vUv - .5));
                if (grain > 0.0) {
                    float noise = fract(sin(dot(gl_FragCoord.xy + phase, vec2(12.9898,78.233))) * 43758.5453) - .5;
                    result += noise * grain * smoothstep(.015,.12,luma);
                }
                gl_FragColor = vec4(max(result, vec3(0.0)), 1.0);
                #include <tonemapping_fragment>
                #include <colorspace_fragment>
            }
        `,
    });
    composer.addPass(output);
    const uniforms = output.uniforms;

    function resizeAuxiliary() {
        occlusion?.setSize(Math.max(1, Math.round(width*pixelRatio/2)), Math.max(1, Math.round(height*pixelRatio/2)));
        bloom?.setSize(Math.max(1, Math.round(width*pixelRatio*.65)), Math.max(1, Math.round(height*pixelRatio*.65)));
    }

    function setOcclusion(enabled) {
        if (enabled && !occlusion) {
            occlusion = new SSAOPass(scene, camera, 256, 144, 12);
            occlusion.kernelRadius = 10;
            occlusion.minDistance = .001;
            occlusion.maxDistance = .035;
            composer.insertPass(occlusion, 1);
            resizeAuxiliary();
        }
        if (occlusion) occlusion.enabled = enabled;
    }

    function configure(values) {
        setOcclusion(values.ao);
        if (occlusion) {
            occlusion.kernelRadius = values.aoRadius;
            occlusion.maxDistance = values.aoRange;
        }
        if (values.bloom && !bloom) {
            bloom = new UnrealBloomPass(new THREE.Vector2(256,144), .46, .48, .95);
            composer.insertPass(bloom, occlusion ? 2 : 1);
            resizeAuxiliary();
        }
        if (bloom) {
            bloom.enabled = values.bloom;
            bloom.strength = values.bloomStrength * .50;
            bloom.threshold = values.bloomThreshold;
        }
        if (values.depth && !depth) {
            depth = new BokehPass(scene,camera,{focus:12,aperture:.0006,maxblur:.0034});
            composer.insertPass(depth, composer.passes.indexOf(output));
        }
        if (depth) {
            depth.enabled = values.depth;
            depth.uniforms.focus.value = values.focus;
            depth.uniforms.aperture.value = values.aperture;
        }
        uniforms.softGlow.value = values.bloom ? 0 : .049 * values.bloomStrength / .46;
        uniforms.threshold.value = values.bloomThreshold;
        uniforms.contrast.value = values.contrast - 1;
        uniforms.saturation.value = values.saturation;
        uniforms.warmth.value = values.temperature;
        uniforms.vignette.value = values.vignette;
        reducedGrain = values.grain;
        renderer.toneMappingExposure = values.exposure;
    }
    return {
        configure,
        resize(viewWidth, viewHeight, ratio) {
            width = viewWidth;
            height = viewHeight;
            if (pixelRatio !== ratio) {
                composer.setPixelRatio(ratio);
                pixelRatio = ratio;
            }
            composer.setSize(width, height);
            resizeAuxiliary();
            uniforms.texel.value.set(1 / (width * ratio), 1 / (height * ratio));
        },
        render(time, reduced) {
            uniforms.grain.value = reduced ? 0 : reducedGrain;
            uniforms.phase.value = Math.floor(time * 24) % 53;
            composer.render();
        },
        setOcclusion,
        read: () => ({ ssao:occlusion?.enabled ?? false, bloom:bloom?.enabled ?? false, depth:depth?.enabled ?? false }),
    };
}
